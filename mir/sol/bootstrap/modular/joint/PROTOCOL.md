# Stock replay of two clients

RIV-222 compares Producer7's original ten claims plus the expanded
reference codec's four claims sequentially (A and AA) versus the union
of their compiled modules (joint). No generated variants. Each joint
run builds and discards a new directory. Compare every common module
byte for byte. Fail on any difference. Check the original two directories,
intersection and union with the unmodified kernels, including exact public
statements, no axioms on public claims and inclusion-exclusion of item counts.

Run on kbld.uk CPU 1, one worker, native Nat. Use one fresh process per
kernel invocation. Each kernel gets six rounds in permutations(A, AA,
joint) order, switching first kernel each round and first separate client
each round. Account for Python controller and child CPU and elapsed time,
including construction, execution, validation and cleanup. Peak RSS is
the largest GNU time process peak for the kernel invocations in an arm,
excluding the controller. No filtering, skipped rounds or extra trials.
Report medians of joint divided by the control mean and the absolute
gap between controls divided by their mean, within each round.

This tests whether sharing *input objects within a single stock replay*
is useful once two clients are already elaborated. There is no reuse
of kernel decisions. It does not measure source construction or edits
and it does not count towards RIV-217's specialization threshold.
