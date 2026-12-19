package main

import "testing"

func TestDatasetSize(t *testing.T) {
	for raw, want := range map[string]int{"": 100_000, "10": 10, "1000000": 1_000_000} {
		if got, err := datasetSize(raw); err != nil || got != want {
			t.Errorf("datasetSize(%q) = %d, %v; want %d", raw, got, err, want)
		}
	}
	for _, raw := range []string{"9", "-1", "1000001", "abc"} {
		if _, err := datasetSize(raw); err == nil {
			t.Errorf("accepted invalid size %q", raw)
		}
	}
}
