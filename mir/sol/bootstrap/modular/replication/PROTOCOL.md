# Producer7 replication protocol

Use the original Producer7 induction audit, with its source dependencies
and all ten published claims. The candidate changes only the addition
case of the private `successors` abbreviation: bind `r y + r z` once
with a local let and use that binder in the overflow test and successor
row. The two forms are definitionally equal by let substitution. This is
a plausible source-level sharing site. The prior profile gives no
definition-level ranking for this workload.

Run on CPU 0 with one worker. Use six triplets of fresh source checks and
proved-kernel replays, with all six permutations of stock A, stock B and
candidate in the order implemented in the runner. Both stock arms use
identical text and stock binaries. Use independent fresh caches per
observation. Report wall time, process CPU time and peak RSS for each
stage, plus the paired differences and duplicate-stock gaps. Audit every
cache using both stock kernels and compare output for the ten public
claims after normalizing scratch paths. The dual checks are untimed.
Finish six triplets or record the first correctness or tool failure
without substituting another candidate. The timings are descriptive and
a reduction smaller than the stock gaps is inconclusive.

A separate standalone timing replay, if supported, is diagnostic. Its
per-item read sets can establish that a declaration was consulted but
cannot count its reductions or attribute time directly to it.

The initial gate compared all printed dependency bodies. It stopped at
the first candidate, since `--show` includes the deliberately edited
private definition. Untimed dual-kernel comparison identified exactly
that body on every differing line. The restart compares the full report
with just those private body lines removed and retains the raw output
digests. Candidate, repeat horizon, arm order, and measured commands stay
as frozen above. The initial raw records are retained separately.
