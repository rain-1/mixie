# Checked rolling-row schedules

RIV-36 starts at Mixie `f93e15e51625a3184f354fa4a41e021bfde41410`.
The standalone AnTT project imports Mixer and uses Rattle
`3237c1496bb7566637d2bacf51c67d8c984d4e56`.

From the Mixie root, with the sibling tools built as in the
[MIR workflow](../../WORKFLOW.md), run

```sh
python3 -B mir/sol/grid-rule/check.py
```

The runner elaborates into a fresh cache, replays that cache with
`antt-core --kernel both --allow-native-ext nat,char,string -j 3`, and
requires `axioms: none` for every named claim. It also checks a
scratch project that asserts five false acceptances and requires a
type mismatch at each. Temporary files live under the ignored `out/`
directory.

## Schedule and bounds

For the update at `(i+1, j+1)`, the shared rule reads north from
the old row at column `j+1` and west from the already computed
cell at `(i+1, j)`. A diagonal schedule also reads the saved value
at `(i, j)`. A constant schedule uses a literal as the third
operand. Each update adds north to west, then adds the third operand.
Both axes have value one. The emitter saves the overwritten north
cell for the next update in either schedule. [Schedule.antt](src/Schedule.antt)

The generalized window carries the old suffix, fresh prefix, west
and saved diagonal on the same locals as `Mixer.DPRow.Window`.
`Row.legacy-run` accepts that original window and its original
continuation on the exact legacy sweep and function table. The
complete run proves initialization, live column bounds, the row
loop, and return, including zero dimensions. [Row.antt](src/Row.antt)
[Run.antt](src/Run.antt)

The workspace has 40 row locals at registers 10 through 49. Admission
checks `y ≤ 40` independently of a registered rule's arithmetic
budget `x + y ≤ limit`. The bound on `limit` makes both inputs and
each decreasing loop counter fit in u64. The rule proves a u64 bound
for every live cell. Since each operand is a natural, this also
bounds the first sum and the third operand whenever they are used.
The MIR proofs establish exact arithmetic even though the emitted
MIR instructions use wrapping addition. [Install.antt](src/Install.antt)

| Rule | Third input | Height plus width | Result |
| --- | --- | --- | --- |
| Paths | Literal 0 | At most 40 | Number of ordinary walks |
| Delannoy | Saved diagonal | At most 40 | Number of walks with diagonals |
| Restart grid | Literal 1 | At most 63 | Twice the ordinary-walk count minus one |

Paths and Delannoy use the shared sweep and retain the original
enumeration contracts on the exact tables returned by `DP.propose`.
The restart grid contributes one new start at every interior cell.
A separate theorem relates its answer to the existing Paths
enumeration. The u64 bound follows from
`count(d,i,j) + 1 ≤ 2^(d+1)`, and its recursive MIR source and
rolling target both have checked executions. At `(2,2)` both return
11 and preserve the original arena. [Examples.antt](src/Examples.antt)
[Source.antt](src/Source.antt)

## Admission and verification

The installer checks the proposed combine opcode and mode, both
bounds, and the complete frontend-admitted source. For source matching
it uses encoded equality and both frontend round trips to prove that
the function tables are equal. A successful installation has
`DPLaw.Verified` for the supplied dimensions and any initial arena,
with a safe successful execution and unique replay result on each
side, equal answers and unchanged memory. The target is call-free
and has a frontend admission proof. Failure returns the original
table. A new constant schedule can supply a `Proved` record with
the appropriate source, arithmetic and output proofs. [Install.antt](src/Install.antt)

The fixtures accept both old schedules and the restart grid. They
cover the joint bound `(23,40)` for restart and the zero-width
boundary `(63,0)`. They reject width 41 at `(1,41)` and arithmetic
budget 64 at `(24,40)`, so each guard is exercised independently.
Multiplication, strict addition and the Paths source under the
restart contract also fall back to their input tables. [Checks.antt](src/Checks.antt)

## Recorded replay

| Command | Result |
| --- | --- |
| `python3 -B mir/sol/grid-rule/check.py` | Fresh elaboration admitted 88 declarations with zero holes. Both kernels replayed 12,876 items. All 33 reported claims had empty axiom dependencies, and all five false acceptance claims were rejected. |
| `python3 -B mir/sol/pass-tests/check.py` | The existing Delannoy composition replay passed with 11 axiom-free claims and rejected its wrong-law mutation. |

The grid replay recorded 6.16 seconds for fresh elaboration,
6.30 seconds for both kernels, and 0.60 seconds for the mutations.
These are checker timings.

## Trust and scope

The replay uses the pinned AnTT kernels, their enabled nat, char
and string extensions, and the imported Rattle MIR semantics. There
are no axiom dependencies in the named claims. The guarantees apply
to the exact MIR tables and the accepted invocation dimensions. A
caller of a returned table must enforce those dimensions, since
the emitted MIR itself assumes the bounds.

The standalone installer requires an explicit proved rule. Discovery
and registration in Mixer's global DP pass, arbitrary combine
operations, and a workspace wider than 40 columns remain outside this
project. C generation, GCC and native execution are outside the
theorems. This check runs the proofs and admission fixtures at the
AnTT level.
