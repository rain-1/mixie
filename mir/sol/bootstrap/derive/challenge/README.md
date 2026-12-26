# Weighted subset fold challenge

The cases and verification protocol were frozen in 68d4efb against
compiler dc77dd44d042ab58ea3014465f3e5d54aff0856b. From this directory,
with the configured AnTT environment loaded, run:

```sh
taskset -c 1 python3 -u check.py
```

Widths 3 and 4 both generated a batch and an all-input law. Both stock
kernels replayed the two laws and 28 concrete equalities with no axioms.
The concrete cases cover seven list lengths per fold and check both the
source and the batch against an oracle that enumerates subsets by index.
Both kernels replayed the original three declarations. The double-count
fold passed its source checks and the compiler returned it byte-for-byte
with its unsupported diagnostic.

Changing the first generated coefficient from 1 to 2 with the original
law in place produced TypeMismatch during elaboration. This mutation
was rejected before an artifact could enter the dual-kernel replay, so
the negative result is an elaboration test.

The [complete run](results.txt) and [initial run](first-attempt.txt)
record all attempts. The initial script called the generator for
double-count and subsequence-weight, then hit a typo while reporting the
successful return from the latter. The complete run fixes only the
reporting typo.
