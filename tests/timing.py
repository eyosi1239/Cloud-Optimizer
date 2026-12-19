"""Read-only timing analysis. Pass the timestamped results directory."""
import argparse
import json
from datetime import datetime
from pathlib import Path
from statistics import quantiles


def analyze(folder):
    """Group slow HTTP completions separated by at most one second."""
    config = json.loads((folder / "config.json").read_text())
    limit = config["plan"]["p95Ms"]
    starts, durations, waits = [], [], []
    with (folder / "k6.jsonl").open() as f:
        for line in f:
            if not any(tag in line for tag in ('"requests_started"', '"http_req_duration"', '"http_req_waiting"')):
                continue
            event = json.loads(line)
            if event["type"] != "Point":
                continue
            data = event["data"]
            stamp = data["time"]
            t = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S.%f%z") if "." in stamp else datetime.fromisoformat(stamp)
            if event["metric"] == "requests_started":
                starts.append(t)
            elif event["metric"] == "http_req_duration":
                durations.append((t, data["value"]))
            elif event["metric"] == "http_req_waiting":
                waits.append((t, data["value"]))
    if len(durations) != len(waits) or len(durations) < 2:
        raise ValueError(f"{folder}: incomplete HTTP timing data")
    if any(d[0] != w[0] for d, w in zip(durations, waits)):
        raise ValueError(f"{folder}: HTTP duration and waiting timestamps differ")

    points = sorted((d[0], d[1], w[1]) for d, w in zip(durations, waits))
    slow = [p for p in points if p[1] >= limit]
    gap, left, right = max(
        (b[0] - a[0], a[0], b[0]) for a, b in zip(points, points[1:])
    )
    groups = []
    for point in slow:
        if not groups or (point[0] - groups[-1][-1][0]).total_seconds() > 1:
            groups.append([])
        groups[-1].append(point)

    slow_ms = sum(p[1] for p in slow)
    return {
        "run": folder.name,
        "requests": len(points),
        "at_or_above_limit": len(slow),
        "p95_http_ms": quantiles([p[1] for p in points], n=100, method="inclusive")[94],
        "slow_wait_pct": 100 * sum(p[2] for p in slow) / slow_ms if slow_ms else None,
        "longest_gap_ms": gap.total_seconds() * 1000,
        "gap_start": left.isoformat(),
        "gap_end": right.isoformat(),
        "starts_inside_gap": sum(left < t < right for t in starts),
        "groups": [
            {
                "first": group[0][0].isoformat(),
                "last": group[-1][0].isoformat(),
                "count": len(group),
                "max_ms": max(p[1] for p in group),
            }
            for group in groups
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Results directory from make benchmark")
    root = parser.parse_args().root
    folders = sorted(
        p.parent for p in root.rglob("summary.json") if (p.parent / "k6.jsonl").exists()
    )
    if not folders:
        parser.error("No completed trials found")
    print(json.dumps([analyze(folder) for folder in folders], indent=2))


if __name__ == "__main__":
    main()
