# Validate probe benchmark evidence

From the bootstrap directory with the benchmark environment loaded, run
`python3 -m modular.probes.evidence /path/to/trace.jsonl`. The command exits
with status 1 on invalid JSON or a protocol mismatch. The same checks are
available as `modular.probes.evidence.validate(rows)` for parsed rows.

The validator requires all 80 observations in round, arm and event order.
It verifies the rotating CPU assignments, toolchain identity, both kernel
replays, pinned graph, source, object and proof fields, source cache hits,
object restores and project roots. Direct and fast use the same staged
expectations. CPU, wall time and peak RSS must be positive integers, and
nonnegative phase CPU charges must sum exactly to total process CPU.

Run `python3 -m unittest modular.probes.test_evidence` to check the four-arm
schedule and corrupted observations without rerunning the workload.
