#!/usr/bin/env bash
set -euo pipefail

# Pin the image and dataset even if a tag or shell setting changes between runs.
image=$(docker image inspect --format '{{.Id}}' "$1")
echo "Image: $image"
# Independently derived by counting occurrences in the first 100,000 PCG(1,2)
# draws from IntN(1_000_000), then reading the counts from largest to smallest.
expected='[999998,999984,999978,999973,999966,999963,999948,999941,999924,999918]'

cid=''
cleanup() {
    if [[ -n "$cid" ]]; then
        docker stop -t 3 "$cid" >/dev/null
        cid=''
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

check_size() {
    local cpus=$1 nano_cpus=$2 limits url response
    # Let Docker choose a free localhost port. Use the same target as manual runs.
    cid=$(make -s --no-print-directory run-image IMAGE="$image" DETACH=-d \
        CPUS="$cpus" MEMORY=2g WORKLOAD_SIZE=100000 PORT=)
    limits=$(docker inspect --format '{{.Image}} {{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}' "$cid")
    if [[ "$limits" != "$image $nano_cpus 2147483648" ]]; then
        echo "Unexpected image or limits: $limits" >&2
        exit 1
    fi

    url="http://$(docker port "$cid" 8080/tcp)"
    response=$(curl -fsS --retry 5 --retry-connrefused --retry-delay 1 --max-time 5 "$url/health")
    if [[ "$response" != '{"status":"ok"}' ]]; then
        echo "Unexpected health response: $response" >&2
        exit 1
    fi
    for attempt in 1 2 3; do
        response=$(curl -fsS --max-time 5 "$url/cpu")
        if [[ "$response" != "$expected" ]]; then
            echo "CPU=$cpus attempt $attempt: unexpected result $response" >&2
            exit 1
        fi
    done
    echo "PASS: $cpus CPU, 2 GiB, /health and 3 /cpu responses: $response"
    cleanup
}

check_size 1 1000000000
check_size 0.5 500000000
