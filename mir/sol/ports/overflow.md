# Decode Digits overflow

With Rattle at `3237c1496bb7566637d2bacf51c67d8c984d4e56`, the original
two-digit expression relied on ordinary `u64` operators to detect an
unrepresentable intermediate. The MIR interpreter faulted with
`Overflow` for both `[18446744073709551615, 0]` (multiplication) and
`[1, 18446744073709551615]` (addition). The corresponding unproved
native binaries returned normally at default optimization and at `-O3`.
Both examples are consistent with arithmetic truncated to 64 bits. The
first wrapped pair is greater than 26 and yields zero readings. The
second wraps to 9 and yields two readings. The discrepancy shows why the
port needs an explicit check before evaluating each potentially
overflowing operation on this compiler revision.

[The port](decode-digits.rt) checks the first element against
`floor(u64::MAX / 10)` before multiplying it by 10. Its addition helper
checks `right <= u64::MAX - left` before adding the second element and
before adding the two recursive counts. The subtraction is representable
for every `u64` left operand. Each failing check calls
`core::process::abort()`. The pinned MIR interpreter reports
`aborted: UserAbort`, and the tested x86-64 native binaries terminate
with `SIGILL` at both optimization levels. The termination mechanism is
target-specific.

The public signature and recursive evaluation order are preserved,
including empty slices, leading zeroes, and arbitrary `u64` elements
when they reach representable operations. In particular, elements in
unvisited positions are skipped. The exact product threshold and exact
maximum sum were exercised successfully. Count-sum overflow was tested
directly through the private addition helper used at the recursive join.
An end-to-end overflow case made of ones would require traversing an
exponential number of recursive calls with the current algorithm. These
checks cover Decode Digits on the pinned compiler and provide executable
evidence for the tested cases.
