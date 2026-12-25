# Exact Set Cover — Iterative-Deepening Decision Search

Exact minimum set cover for batches of instances (U ≤ 40, M ≤ 64, T ≤ 64): reductions first, then a depth-first decision search for a cover of k subsets, k rising from a lower bound, pruned by packing and parallel gain bounds.

[![make.fun](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![rank](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/achields/exact-set-cover-20261225/rank.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![reward](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/achields/exact-set-cover-20261225/reward.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918)

Entry for the Make.fun bounty "Exact Set Cover Benchmark (Python)":
https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918

`main.py` reads the single file in `$MAKEFUN_INPUT_DIR` (default `/input`):
line 1 is T, each instance is `U M` followed by M lines `k` plus k element
indices. It writes one answer per line to `$MAKEFUN_OUTPUT_DIR` (default
`/output`) under the same id with a `.out` suffix: the fewest subsets
covering `{0..U-1}`, or `-1` if some element is in no subset.

## Method

Subsets and uncovered elements are Python integer bitmasks. Each instance
is reduced before searching: duplicate/empty subsets dropped, dominated
subsets removed, essential subsets forced (an element in exactly one
subset), and dominated elements removed (if every subset holding f also
holds e, covering f covers e). Remaining elements are relabelled by
increasing degree, so the lowest set bit of the uncovered mask is always
a rarest element to branch on.

The search is iterative deepening over the decision problem "can k subsets
cover what is left?", starting from a size lower bound (fewest largest
subsets whose sizes reach the element count) and stopping at a greedy
upper bound. It branches on the rarest uncovered element over the subsets
containing it, largest gain first, skipping candidates whose covered part
is contained in an earlier candidate. Three bounds prune: uncovered count
against `k * largest subset size`; a greedy packing of uncovered elements
no two of which share a subset (precomputed conflict masks); and the sum
of the k largest subset gains against the uncovered count. Gains for all
subsets at once come from byte tables — for each byte of the uncovered
mask, a 256-entry table holds one byte per subset packed into a big
integer, and adding the five entries gives every gain in parallel (gains
are ≤ 40, so no byte carries). Failed uncovered masks are memoised with
the largest k they failed for. Only `os` is imported.

## Checks

All four kit examples reproduce the reference output exactly (brief
example, 40-instance edges, 61-instance practice, 60-instance large).
512 randomized small instances (U ≤ 14, M ≤ 16, including empty subsets
and impossible instances) match a brute-force optimum. Three hard random
batches of 64 instances at U=40, M=64 (fixed sizes 3/4/6, chance 8%/15%,
hidden covers, fixed element degree, mixed sizes) each solve in
365–515 ms whole-process locally and agree with an independent
branch-and-bound implementation on every answer.

Whole-process timings on the kit examples (local Python 3.12, best of 3,
interpreter start included): brief 30 ms, edges 111 ms, practice 275 ms,
large 234 ms — well inside the 1.7 s per-test cap.

## License

MIT — see `LICENSE`.
