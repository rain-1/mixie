# Generation cost and RIV-217

Use the RIV-233 workload on kbld.uk with reviewed AnTT binaries and native
Nat. Keep the existing holdout sealed. Run four rounds in fixed arm order
inc, fast, ii, direct. Launch the four workers concurrently. Assign slots to
CPUs 1, 2, 3 and 4 and rotate by one position each round. Keep other swarm
work on CPUs 0 and 5 during the run. Use one worker per invocation, fresh
process per event, private initially empty store per arm and round. Retain
all 80 observations in round, slot, event order. Stop on failure. Cold
means empty application caches with the OS page cache retained.

* inc and ii are the original incremental stock controls.
* fast is incremental staging with shared elaboration prerequisites and
  AnTT normalizer probes, as in RIV-233.
* direct derives the same Take and Offsets sources with bounded reduction
  of the recognized source equations. It has no probe cache to seed.

Run cold, restart, proof, offsets and common in that order. Use the same
cumulative edits, expected source and object pins, three staged-only
modules, 24 public signatures, six additional staged laws, zero axiom
dependencies and both complete kernel replays as RIV-233. The two staged
arms must regenerate both definitions on cold, neither on restart or proof,
Offsets on the checksum edit, and both on the common dependency edit.
Every invocation charges identity, restore, source preparation and lookup,
projects, elaboration, guards, audit, report, publication and residual
process CPU. Record wall time and maximum GNU time RSS. Exclude scratch
cleanup. No timing credit for omitting any proof check.

For each round sum CPU and elapsed over all five events per arm, and take
maximum peak RSS. Compare direct and fast individually to the mean of inc
and ii. Also compare direct to fast. Report median within-round ratios,
deltas, number of wins and duplicate-control gaps. Charge the **entire**
five-event sequence to the release decision. Never count generation time
alone as net savings. Report the preparation and elaboration sum per pair
to identify work moved out of the probes.

RIV-217 requires median direct CPU at most 90% of incremental stock on a
substantial graph plus repeatable savings on an independent family.
Repeat the six Producer7 triplets under the existing replication protocol
as a separate test of non-codec sharing. This is a different optimization
and cannot by itself establish generality of the Take and Offsets rewrite.
Keep ordinary definitions as the default in the absence of both signals.

## Confirmation after the input review

The first 80 cells used commit 7339c12. Mutation tests revealed missing
checks for overlapping clauses and shadowed names outside the reviewed
workload. Repeat the same four rounds after strengthening input checks.
Keep both raw traces and report both comparisons separately. Use the
second complete run for the shipping code. No change to arms, input
programs, comparison method, duration or acceptance criteria.
