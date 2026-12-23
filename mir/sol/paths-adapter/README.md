# Production Paths MIR adapter

RIV-35 certifies the production Rattle Paths entry as an input to Mixie's
existing Words and DP pipeline. The [verdict bridge](Verdict.core.antt)
applies the adapter to `Quoted-paths_source.code` in the cache written by
`rattle verdict --mir`. The bridge calls the same checker as a downstream
client. It also transports the certificate back to the source theorem's
crate using the verifier's `Program.paths_source-is_same` equality. The
kernels read the original quotation declarations from the verdict cache.

## What changes at the boundary

| Part | Production Paths | Mixie arena Paths |
| --- | --- | --- |
| Entry and recursive callee | `11582104213876096391` in the linked verdict | Dense slot `0` in a one-function table |
| Parameters and result | `u64, u64 → u64`, with coordinates in locals 0 and 1 | `raw_pointer, u64, u64 → u64`, with coordinates in locals 1 and 2 |
| Private locals | 15 variables. Tests in 5 and 6, decrements in 7 and 8, child results in 3 and 4, sum in 2 | 9 variables. Shared Boolean scratch in 3, decrements in 5 and 6, child results in 7 and 8, sum in 9 |
| Guards | Two early returns of 1 in sequence | Nested conditionals returning 1 on either axis |
| Arithmetic and calls | Strict subtraction immediately before its respective recursive call, then strict addition | Both wrapping decrements before the calls, then wrapping addition. Both calls pass the arena pointer |

[Shape](src/Shape.antt) requires full equality of the selected function
with the supported production shape, including types, generics, all
operands, statement order and both recursive targets. It takes the source
ID as an argument and checks the linked lookup at that ID. The other
verdict entry, `main`, stays in the source program and is outside the
normalization. Exact `MIRFront.recover` declines the production form.
The resulting [arena table](../../src/TenGrid.antt) uses the existing
`TenInputs.paths-input` witness of `MIRFront.Admitted`, with exact
recovery, validity, encoding and recompilation.

[Execution](src/Execution.antt) evaluates the strict operations in the
upstream denotation. Each decrement runs after both positive-coordinate
checks and decreases the sum by one. The recursive results sum to the
route count and fit a `u64` by the source contract. The two axis clauses
return 1 without a recursive call. The proof constructs a
`FrameBudget.Budget` at depth `x + y` and inverts every successful
source replay. For any initial memory, a successful source replay
returns the route count and leaves that memory unchanged.

[Adapter](src/Adapter.antt) proves that the dynamic guard accepts exactly
when the **natural** sum `x + y ≤ 40`, including both axes. It combines
the source proof with the existing arena recurrence proof to give
successful replay in both directions for every arena and every input
within that bound, with equal return value and final memory. The two
invocations have different ABIs. The arena proof applies at entry 0 with
the canonical pointer and caller-supplied arena block. Effect trees,
intermediate frame events, faults and runtime resources are outside the
successful replay relation.

## Reproduce

Run both commands from the Mixie root after setting up the pinned tools.
[MIR workflow](../../WORKFLOW.md)

```sh
RATTLE_BIN="$PWD/.tools/rattle" python3 -B mir/sol/paths-source/check.py
python3 -B mir/sol/paths-adapter/check.py "out/sol/paths-source/production-<printed-run-id>"
```

The second command takes the production directory printed by the first
command. It elaborates the standalone project into a fresh cache, replays
it in both kernels without an axiom allowlist, then replays the original
production caches and bridge together in both kernels. The combined
replay permits the two standard declarations present in the stock
verdict caches, `Prim.Axiom.ac` and `Prim.Axiom.lem`. Every named claim
must report empty transitive axiom dependencies. Logs, revisions and
binary and quotation digests go under `out/sol/paths-adapter/verdict-*/`.
The driver only writes `passed` after the replays and mutation checks.

The original quote supplies the input for both mutations. The first
changes the first guard's literal operand from 0 to 1. The second
inserts a `with_storage` statement with destination local 9. Both
kernels check the computed refusal of each changed table, and the new
kernel rejects an attempted acceptance proof for each at the named
declaration. The bound checks cover the origin, the two axis endpoints
at 40, the interior edge (20,20), both axes at 41, the interior (20,21)
and the overflow-sensitive pair (`u64::MAX`,1). The replay witnesses
specialized to the quote include (0,40) and (40,0) returning 1,
(39,1) returning 40, and (2,3) returning 10.

## Replay record

The production driver ran on Mixie base
`94330702367b6f06aeb02f5bac6ee2bd646a0234`. Its binary verdict SHA-256 was
`a86e7ea080c5481524a47e4f6cfaa6df339f7e76adedf871c088e9bab1d7ab06`.
The adapter checks that digest together with the SHA-256 of the entire
`Quoted-paths_source.oantt` from the same production runs,
`181232ff706faa245007ade80031685e15361f354cae1755fb76afbf9f6dadfc`.
A changed binary beside a valid cache, or a stale quotation beside the
expected binary, fails before admission. This identity check pins the
artifact pair to the reviewed build. It still trusts Rattle's serializer.
A different build that changes either file requires a new comparison of
the paired outputs before updating the pins.

The fresh adapter run admitted 60 declarations with zero holes. It replayed
11 named standalone declarations and 13 named bridge and production
declarations in both kernels, each with `axioms: none`. The two attempted
admissions failed with `BoundaryMismatch`. The adapter check took 107.504 s
after the production export. See `adapter-kernels.txt`,
`verdict-kernels.txt` and the refusal logs in the run directory.

## RIV-39 handoff

Call `Adapter.adapt system code id` on a verdict's `CrateCode` with its
actual system call table and selected Paths ID. On `some h`, pass
`Shape.input` and `h.admitted` to the existing DP installer or use
`PassDP.optimize (DPInstall.grid false)` on its arena slots. Use
`Adapter.agreement system code id h` with a proof of `x + y ≤ 40`
to move a successful replay between the compiler invocation and that
admitted arena input. The existing `PassDP.agree` or `PassDP.correct`
then connects the arena input to the DP output. `SolPathsVerdict.certified`
and `SolPathsVerdict.agrees` are concrete instances for the production
Paths verdict.

This is an exact, partial adapter for the Paths lowering at Rattle
`3237c1496bb7566637d2bacf51c67d8c984d4e56`, x86-64 Linux, and
`max_type_depth = 128`. The bridge pins the crate name, production
entry ID, core names and cache format. The recognizer independently
checks the entire layout of the selected entry. A compiler change that
alters it needs a new check and, if the shape changes, a new semantic
proof. The reference frontend's storage scopes are outside this subset.
The replay relies on the native nat, char and string extensions and
Rattle's source lowering and translation of written contracts. The
production binary writer is trusted to serialize the verdict's code.
The formal binding is to the verifier quotation. Native code generation,
rewriting `main`, installing the arena ABI into the source crate and a
general compiler-MIR normalizer are outside this proof.
