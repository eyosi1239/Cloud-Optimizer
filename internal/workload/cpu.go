package workload

import (
	"math/rand/v2"
	"slices"
)

const topCount = 10

// Dataset uses fixed seeds so separate runs start with identical input.
func Dataset(size int) []int {
	rng := rand.New(rand.NewPCG(1, 2))
	values := make([]int, size)
	for i := range values {
		values[i] = rng.IntN(1_000_000)
	}
	return values
}

// Sort the full input on each request. A partial sort would change the workload.
func topTen(input []int) []int {
	values := slices.Clone(input)
	slices.Sort(values)
	top := values[max(0, len(values)-topCount):]
	slices.Reverse(top)
	return top
}
