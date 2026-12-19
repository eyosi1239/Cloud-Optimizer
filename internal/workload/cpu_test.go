package workload

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"slices"
	"testing"
)

func TestCPURepeatedRequests(t *testing.T) {
	input := []int{2, 9, 1, 7, 9, 5, 4, 8, 3, 0, 6, 2}
	original := slices.Clone(input)
	want := []int{9, 9, 8, 7, 6, 5, 4, 3, 2, 2}
	handler := NewHandler(input)
	for range 3 {
		rec := httptest.NewRecorder()
		handler.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/cpu", nil))
		if rec.Code != http.StatusOK || rec.Header().Get("Content-Type") != "application/json" {
			t.Fatalf("unexpected response: %d %v", rec.Code, rec.Header())
		}
		var got []int
		if err := json.Unmarshal(rec.Body.Bytes(), &got); err != nil {
			t.Fatal(err)
		}
		if !slices.Equal(got, want) || !slices.Equal(input, original) {
			t.Fatalf("got %v, want %v; input after request: %v", got, want, input)
		}
	}
}

func TestGeneratedWorkload(t *testing.T) {
	input := Dataset(100_000)
	if len(input) != 100_000 || !slices.Equal(input, Dataset(100_000)) || slices.IsSorted(input) {
		t.Fatal("expected reproducible unsorted input of the requested size")
	}
	// Check the answer independently by removing one maximum at a time.
	got := topTen(input)
	if len(got) != 10 {
		t.Fatalf("got %d results, want 10", len(got))
	}
	for _, value := range got {
		want := slices.Max(input)
		if value != want {
			t.Fatalf("got %d, want %d", value, want)
		}
		i := slices.Index(input, want)
		input = slices.Delete(input, i, i+1)
	}
}
