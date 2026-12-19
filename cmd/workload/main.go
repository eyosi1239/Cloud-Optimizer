package main

import (
	"errors"
	"log/slog"
	"net/http"
	"os"
	"strconv"
	"time"

	"github.com/eyosi1239/Cloud-Optimizer/internal/workload"
)

func datasetSize(raw string) (int, error) {
	if raw == "" {
		return 100_000, nil
	}
	size, err := strconv.Atoi(raw)
	if err != nil || size < 10 || size > 1_000_000 {
		return 0, errors.New("WORKLOAD_SIZE must be an integer between 10 and 1000000")
	}
	return size, nil
}

func main() {
	size, err := datasetSize(os.Getenv("WORKLOAD_SIZE"))
	if err != nil {
		slog.Error(err.Error())
		os.Exit(1)
	}
	addr := os.Getenv("WORKLOAD_ADDR")
	if addr == "" {
		addr = "127.0.0.1:8080"
	}
	server := &http.Server{
		Addr:              addr,
		Handler:           workload.NewHandler(workload.Dataset(size)),
		ReadHeaderTimeout: 5 * time.Second,
	}

	slog.Info("starting workload", "addr", addr, "size", size)
	if err := server.ListenAndServe(); err != nil {
		slog.Error("workload stopped", "error", err)
		os.Exit(1)
	}
}
