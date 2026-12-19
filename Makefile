IMAGE ?= cloud-optimizer-workload:local
PORT ?= 8080
export WORKLOAD_SIZE

.PHONY: help doctor test run image container smoke

help:
	@echo "doctor     Check Go, Docker and k6"
	@echo "test       Run Go tests and vet"
	@echo "run        Start the workload locally"
	@echo "image      Build the local Docker image"
	@echo "container  Build and run the workload on localhost"
	@echo "smoke      Check the running workload with k6"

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
	docker run --rm -e WORKLOAD_SIZE -p 127.0.0.1:$(PORT):8080 $(IMAGE)

smoke:
	k6 run --no-usage-report -e BASE_URL=http://127.0.0.1:$(PORT) tests/k6/smoke.js
