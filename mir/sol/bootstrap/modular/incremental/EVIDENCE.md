# Benchmark trace validation

From the incremental directory, run the validator on decoded JSONL rows in
file order before computing statistics. It accepts a complete three-round
trace and raises `ValueError` on mismatches.

Each arm's pinned source and object graphs, checked item totals, public
statements, law signatures and two kernel verdict labels must match the
event. The validator checks CPU placement, generated-source hits, toolchain
identity, and the total and phase CPU measurements. It derives expected object
restores from the pinned digests published by earlier events in the same arm
and uses the root planner to check the scheduled roots.

Validation checks the recorded evidence against the manifests and protocol.
The timed verifier executes the kernel and cache checks that produce that
evidence.
