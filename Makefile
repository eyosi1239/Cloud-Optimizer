IMAGE ?= cloud-optimizer-workload:local
PORT ?= 8080
CPUS ?= 1
MEMORY ?= 2g
export WORKLOAD_SIZE

.PHONY: help doctor test run image container run-image verify-limits smoke pilot benchmark

help:
	@echo "doctor     Check Go, Docker and k6"
	@echo "test       Run Go tests and vet"
	@echo "run        Start the workload locally"
	@echo "image      Build the local Docker image"
	@echo "container  Build and run the workload on localhost"
	@echo "run-image  Run an existing image (defaults to CPUS=1 MEMORY=2g)"
	@echo "verify-limits  Check 1 and 0.5 CPU at 2 GiB on the same image"
	@echo "smoke      Check the running workload with k6"
	@echo "pilot      Run 15 seconds of CPU traffic against the running service"
	@echo "benchmark  Build once and run the full local CPU comparison"

doctor:
	go version
	docker version
	docker buildx version
	k6 version

test:
	go test ./...
	go vet ./...

run:
	WORKLOAD_ADDR=127.0.0.1:$(PORT) go run ./cmd/workload

image:
	CGO_ENABLED=0 GOOS=linux go build -o bin/workload ./cmd/workload
	docker build -t $(IMAGE) .

container: image
	@$(MAKE) run-image

run-image:
	docker run --rm $(DETACH) --cpus="$(CPUS)" --memory="$(MEMORY)" \
		-e WORKLOAD_SIZE -p 127.0.0.1:$(PORT):8080 $(IMAGE)

verify-limits: image
	bash tests/docker/verify-limits.sh "$(IMAGE)"

smoke:
	k6 run --no-usage-report -e BASE_URL=http://127.0.0.1:$(PORT) tests/k6/smoke.js

pilot:
	k6 run --quiet --no-usage-report -e BASE_URL=http://127.0.0.1:$(PORT) -e PROFILE=pilot tests/k6/cpu.js

benchmark: image
	python3 tests/benchmark.py --image "$(IMAGE)"
