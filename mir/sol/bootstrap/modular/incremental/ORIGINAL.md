# Archived non-audit CPU overhead

The staged arm used **3.872 more seconds of non-audit CPU** than the
mean of the two stock controls at the median of four paired rounds. The
median absolute gap between those controls was 0.073 seconds. Staged used
more non-audit CPU in every round and at every event. Cold had the largest
median delta, followed by common and offsets. These are aggregate CPU
measurements and do not attribute the overhead to a particular operation.

| Event | Round 0 (s) | Round 1 (s) | Round 2 (s) | Round 3 (s) | Median delta (s) | Median control gap (s) | Staged wins |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cold | 1.197 | 1.350 | 1.377 | 1.388 | 1.364 | 0.042 | 0/4 |
| Restart | 0.301 | 0.321 | 0.311 | 0.297 | 0.306 | 0.006 | 0/4 |
| Proof | 0.286 | 0.310 | 0.313 | 0.306 | 0.308 | 0.007 | 0/4 |
| Offsets | 0.759 | 0.782 | 0.851 | 0.799 | 0.791 | 0.003 | 0/4 |
| Common | 1.096 | 1.097 | 1.170 | 1.093 | 1.096 | 0.007 | 0/4 |
| Full trace | 3.640 | 3.860 | 4.021 | 3.884 | 3.872 | 0.073 | 0/4 |

From bootstrap, run `python3 -m modular.incremental.original` to
reproduce [original.json](original.json) from
[trace.jsonl](../scale/results/trace.jsonl). Each arm's non-audit CPU is
`cpu_ns - audit_ns`. A delta is staged minus the mean of A and AA, and a
win requires a strictly negative delta. The control gap is the absolute
difference of A and AA. The full trace sums all events for each arm within
each round before computing deltas, gaps, and medians.
