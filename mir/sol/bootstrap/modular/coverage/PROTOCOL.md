# Four-unit replay protocol

[RIV-220](https://linear.app/river000/issue/RIV-220) asks how much the
two generated modules together change **kernel replay** on the exact
four RIV-219 units. Freeze the expanded reference as the baseline, since
it establishes the same public claims. The original fixture rejects
three inputs. Keep the two kernels separate and run six rounds on core 1
with one worker per process on kbld.uk.

Rebuild the four inputs. Check the original diagnosis pins, independently
build reference A, reference AA and staged, and audit the statements,
counts, generated laws and open substitution before timing. Use the same
two generated sources in both kernel comparisons. Then execute one fresh
kernel process per sample. Use the six permutations of (A, AA, staged)
in that order as produced by Python itertools.permutations, alternating
which kernel goes first, new first on even zero-based rounds. Require a
passing and stable verdict for each arm and kernel. Recheck that the
proof objects have not changed. No discarded rounds or adaptive stopping.

Use the median of staged divided by the control mean within each round.
Report the median relative absolute gap between controls and the number
of wins, CPU as primary, elapsed time and peak resident memory alongside.
This excludes source generation, verification of the separate substitution
project, invalidation and elaboration. RIV-217 still requires 10% net
savings including setup and independent evidence outside this family.
No data here can justify automatic selection. Stop after these 36 samples.
