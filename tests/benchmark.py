"""Run the local CPU comparison with Docker and k6. Python standard library only."""
import argparse
import json
import platform
import shutil
import subprocess as sp
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen


def now():
    return datetime.now(timezone.utc).isoformat()


def output(*args):
    return sp.check_output(args, text=True).strip()


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def sample(container, path, stop):
    with path.open("w") as stream:
        while not stop.is_set():
            raw = output("docker", "stats", "--no-stream", "--format", "{{json .}}", container)
            print(json.dumps({"time": now(), **json.loads(raw)}), file=stream, flush=True)


def load(script, url, profile, folder):
    with (folder / "metrics.json").open("w") as metrics, (folder / "k6.log").open("w") as log:
        proc = sp.run(["k6", "run", "--quiet", "--no-usage-report",
                       "-e", "BASE_URL=" + url, "-e", "PROFILE=" + profile,
                       "--out", "json=" + str(folder / "k6.jsonl"), script],
                      stdout=metrics, stderr=log)
    # k6 exits with 99 when a threshold fails. Preserve that run's evidence.
    if proc.returncode not in (0, 99):
        raise RuntimeError(f"See {folder}/k6.log (exit {proc.returncode})")
    return proc.returncode


def summarize(folder, profile, code):
    metrics = json.loads((folder / "metrics.json").read_text())
    target = profile["rate"] * profile["seconds"]
    started = metrics["requests_started"]["count"]
    finished = metrics["http_reqs"]["count"]
    drops = metrics["dropped_iterations"]["count"]
    samples = [json.loads(line) for line in (folder / "container.jsonl").read_text().splitlines()]
    complete = (target <= started <= target + 1 and started == finished == metrics["iterations"]["count"]
                and drops == 0 and len(samples) >= 2)
    verdict = ("fail" if code else "pass") if complete else "inconclusive"
    return dict(scheduled=target, started=started, completed=finished, drops=drops,
                rps=metrics["http_reqs"]["rate"], p95_ms=metrics["successful_latency"]["p(95)"],
                error_rate=metrics["request_failures"]["rate"], wrong=metrics["wrong_answers"]["count"],
                samples=len(samples), exit_code=code, verdict=verdict)


def trial(root, config, plan):
    folder = root / config["id"]
    folder.mkdir()
    save(folder / "config.json", config)
    cid = output("docker", "run", "--rm", "-d", "--cpus", str(config["cpu"]), "--memory", "2g",
                 "-e", f"WORKLOAD_SIZE={plan['datasetSize']}", "-p", "127.0.0.1::8080", config["image"])
    try:
        limits = output("docker", "inspect", "--format",
                        "{{.Image}} {{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}", cid)
        if limits != f"{config['image']} {int(config['cpu'] * 1e9)} 2147483648":
            raise RuntimeError(f"Unexpected limits: {limits}")
        url = "http://" + output("docker", "port", cid, "8080/tcp")
        output("curl", "-fsS", "--retry", "5", "--retry-connrefused", "--max-time", "5", url + "/health")
        with urlopen(url + "/cpu", timeout=5) as res:
            if json.load(res) != plan["expected"]:
                raise RuntimeError("Top ten mismatch before warm-up")
        warm = folder / "warmup"
        warm.mkdir()
        load(root / "cpu.js", url, "warmup", warm)
        stop = threading.Event()
        with ThreadPoolExecutor(max_workers=1) as pool:
            config["start"] = now()
            sampler = pool.submit(sample, cid, folder / "container.jsonl", stop)
            try:
                code = load(root / "cpu.js", url, config["profile"], folder)
            finally:
                config["end"] = now()
                save(folder / "config.json", config)
                stop.set()
                sampler.result()
        result = summarize(folder, plan["profiles"][config["profile"]], code)
        save(folder / "summary.json", result)
        print(folder, result, flush=True)
    finally:
        try:
            logs = sp.check_output(["docker", "logs", "--timestamps", cid], stderr=sp.STDOUT, text=True)
            with (folder / "app.jsonl").open("w") as stream:
                for line in logs.splitlines():
                    print(json.dumps({"log": line}), file=stream)
        finally:
            sp.run(["docker", "stop", "-t", "3", cid], check=True, stdout=sp.DEVNULL)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="cloud-optimizer-workload:local")
    args = parser.parse_args()
    root = Path("results") / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root.mkdir(parents=True)
    for filename in ("cpu.js", "cpu.json"):
        shutil.copyfile(Path("tests/k6") / filename, root / filename)
    shutil.copyfile(__file__, root / "benchmark.py")
    plan = json.loads((root / "cpu.json").read_text())
    common = dict(image=output("docker", "image", "inspect", "--format", "{{.Id}}", args.image),
                  host=platform.platform(), k6=output("k6", "version"), go=output("go", "version"),
                  docker=output("docker", "version", "--format", "{{.Server.Version}}"),
                  memory_bytes=2147483648, plan=plan)
    print(root, common["image"], flush=True)
    for order, profile in enumerate(["steady"] * 6 + ["burst"] * 2, 1):
        cpu = 1 if order % 2 else 0.5
        trial(root, dict(common, id=f"{order:02}-{profile}-{cpu}cpu", cpu=cpu, profile=profile), plan)


if __name__ == "__main__":
    main()
