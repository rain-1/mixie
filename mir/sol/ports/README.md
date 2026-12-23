# The original ten workloads in Rattle source

Run `make -C mir source-ports` from the repository root with the
[pinned tools and Chez](../../WORKFLOW.md). Set `RATTLE_BIN` to the
production compiler or install it at `.tools/rattle`. To replay a single
workload, run `python3 -B mir/sol/ports/check.py --case decode-digits`.

The driver gets the historical inputs from [the shared manifest](../../mvp/ten_cases.py)
and evaluates the original Scheme functions with Chez. It checks the answers
against the recorded examples, emits a Rattle caller for each workload,
interprets its production MIR, and runs an independently built Linux binary.
Each caller compares the full u64 result before returning an exit code.
The Paths caller replaces the pilot's fixed example entry point. The
other callers append a main function to the library source.

| Entry | Shared answer | Modeled source work |
|---|---:|---:|
| [Nonadjacent](../nonadjacent-source/nonadjacent.rt) | 8 | 16 iterations |
| [Stair Cost](stair-cost.rt) | 8 | 3,193 calls |
| [Take Ends of Pair](take-ends-of-pair.rt) | 23,254 | 1,973 calls |
| [Segment Products](segment-products.rt) | 130,767,436,800 | 1,219 calls |
| [Pair or Pay](pair-or-pay.rt) | 7 | 1,973 calls |
| [Broken Bridge](broken-bridge.rt) | 1,597 | 3,193 calls |
| [Tilings With Holes](tilings-with-holes.rt) | 987 | 1,973 calls |
| [Decode Digits](decode-digits.rt) | 987 | 1,973 calls |
| [Paths](../paths-source/paths.rt) | 12,870 | 25,739 calls |
| [Delannoy](delannoy.rt) | 8,989 | 13,483 calls |

The eleventh challenge, Bandwidth Blocks, is outside this historical set.
[The work model](work.py) counts recurrence entries including the root
and base cases, excluding wrappers. It follows the branch guards for the
counting problems. In the full binary and ternary grid trees the number of
leaves equals the route count. Nonadjacent uses a reverse loop.

A fresh directory under `out/sol/ports/` holds the generated source,
MIR, interpreter results, executables and `report.json`. The report records
artifact hashes, compiler identity, modeled work, harness proof and admission
status, and median elapsed nanoseconds for five native process launches.
These times include process startup and the result comparison. The compiler
can optimize known arguments. Use the [arena measurements](../../ten/DP.md)
for executed MIR statement counts on the separately verified tables.

## Evidence and bounds

All ten generated harnesses use `build --unproved`. They exercise shared
examples without requesting a proof verdict or Mixer admission. An untried
admission is distinct from a rejection. The [Paths pipeline](../paths-pipeline/README.md)
checks the original annotated entry and its transformation separately.
The [Nonadjacent theorem](../nonadjacent-proof/README.md) applies to the
arena scan under a span and arithmetic bounds. The production borrow still
needs a checked link to that span. The other eight ports have executable
comparisons only. The existing [counting and optimality theorems](../../ten/README.md)
cover the arena tables.

The regression suite compares eight Delannoy cases and 53 array cases
with Scheme. The array tests also require the MIR interpreter to report
overflow inside Decode Digits for both multiplication and addition.
For `[1, 18446744073709551615]`, the unproved native build returned normally
during review even though forming the two-digit value overflows. Keep
native comparisons inside the arithmetic bounds of `TenSpec.Fits`.

## Reference admission survey

Run `python3 -B mir/sol/ports/admission.py` to check the same source
files through the [reference frontend probe](../frontend/README.md).
Its fresh directory contains the normal forms and `admission.json`
with per-source digests. With an empty core the frontend refused all
eight slice programs with `no such method`, before Words recovery.
It compiled both grids, and Words recovery declined both entry functions.
The production compiler uses the real core for the slice tests. The
[production Paths adapter](../paths-adapter/README.md) handles that
pilot separately from the reference Words probe.
