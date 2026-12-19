package main

import (
	"log/slog"
	"net/http"
	"os"
	"time"

	"github.com/eyosi1239/Cloud-Optimizer/internal/workload"
)

func main() {
	addr := os.Getenv("WORKLOAD_ADDR")
	if addr == "" {
		addr = "127.0.0.1:8080"
	}
	server := &http.Server{
		Addr:              addr,
		Handler:           workload.NewHandler(),
		ReadHeaderTimeout: 5 * time.Second,
	}

	slog.Info("starting workload", "addr", addr)
	if err := server.ListenAndServe(); err != nil {
		slog.Error("workload stopped", "error", err)
		os.Exit(1)
	}
}
