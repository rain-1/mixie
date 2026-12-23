# Decode Digits overflow guards

Run `python3 mir/sol/ports/guards/check.py` from the Mixer checkout.
The script uses the adjacent Rattle checkout's release AnTT binaries,
elaborates into a fresh cache, replays with both kernels, and requires
axiom-free dependency reports for the listed claims.

The multiplication guard accepts exactly when ten times the operand is
a `Word`. The checked-add guard accepts exactly when the sum is a
`Word`, given a word-sized left operand so the guard's subtraction is
representable. Together the guards accept exactly when the mathematical
pair fits. The theorems apply to arbitrary `u64` elements since they
quantify over natural numbers without a decimal-digit restriction.

`room-safe` and `room-complete` connect the pair and count-addition
guards to `TenSpec.room digits` given a word-sized left count. This
equivalence concerns arithmetic at a step where both sets of guards
are considered. The executable reaches the count guard only when the
pair is at most 26, and its early returns can skip pair formation too.

The proof checks rejection for `[u64::MAX, 0]` at multiplication and
`[1, u64::MAX]` at addition. It checks acceptance at the boundary
`[floor(u64::MAX / 10), 5]`, whose pair is exactly `u64::MAX`.
