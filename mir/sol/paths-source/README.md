# Recursive Paths from Rattle source

[paths.rt](paths.rt) makes two recursive calls for positive coordinates and
returns one on either axis. The precondition adds the inputs as mathematical
naturals and requires their sum to be at most 40. The postcondition uses
`TenGrid.count false (x + y) x y`. The [standalone contract proof](src/Contract.antt)
identifies that count with the length of TenGrid's list of right/down routes,
proves its recurrence and both base cases, and uses `TenBounds.grid` to prove
that the sum of the two recursive results fits in a `u64`.
[Rattle's invariant file](proofs/Invariants.antt) supplies the measure `x + y`.
Each recursive call decreases it by one. The small `main` keeps Paths
reachable in the closed verdict.

## Reproduce

From the Mixie root, use the clean sibling Rattle checkout at
`3237c1496bb7566637d2bacf51c67d8c984d4e56`, with `antt` and `antt-core`
from [the MIR workflow](../../WORKFLOW.md), the generated Rattle call table,
and a production `rattle` binary bootstrapped from that revision.

```sh
RATTLE_BIN=/absolute/path/to/rattle python3 -B mir/sol/paths-source/check.py
```

With `RATTLE_BIN` unset the driver uses `../rattle/rattle/build/rattle`.
It creates a fresh directory under `out/sol/paths-source/`, checks the
standalone AnTT project, then runs the production CLI's `contracts`,
`theorem` and `verdict --mir` steps. It uses the pin's ordered Linux logic
and adds Mixer and this contract as AnTT libraries. The driver reports
completion after independent replay with both kernels and a dependency
report with no axioms for each named claim. It also reruns the production
proof on a fresh copy that returns two on the first axis. The mutated
contracts must compile and the theorem step must reject the return proof.

- `paths.verdict.mir` contains the production verdict's binary MIR.
- `verdict-quoted.core.antt` prints the verdict's own AnTT quotation,
  including its function IDs and declaration tables.
- `verdict-paths.txt` prints the named Paths function from the verifier's
  source theorem cache.
- `verdict-paths.diff` is a textual comparison against
  [the arena input](../../ten/paths.mir). The arena input is read after
  checking and export to construct the diff.
- `contract-kernels.txt` and `verdict-kernels.txt` contain the statements
  and dependency reports. The latter includes the generated source clauses,
  the measure, the Paths theorem, and the verdict's quotation equality.
- `wrong-axis/theorem.txt` records the production rejection.
- `revisions.txt` records both Git revisions and the verifier binary digest.

The reference frontend is a separate diagnostic for the same annotated
source. It uses an empty core and a dependency-free client, as in
[the frontend pilot](../frontend/README.md).

```sh
python3 -B mir/sol/paths-source/check.py --reference
```

This checks the standalone mathematical lemmas and emits the reference
frontend's normal forms and diff. Words recovery declines on this
reference output. The reference frontend does not generate or check
the source contract's proof obligations.

## Compare the emitted functions

| Property | Production verifier | Reference frontend | Arena fixture |
| --- | --- | --- | --- |
| Paths ID and both recursive targets | `11582104213876096391` | `2` | `0` |
| Parameters → result | `u64, u64 → u64` | `u64, u64 → u64` | `raw_pointer, u64, u64 → u64` |
| Local variables, excluding parameters | 15 | 70 | 9 |
| `with_storage` scopes | 0 | 19 | 0 |
| Addition and subtraction | strict | strict | wrapping |

The production quotation contains Paths and the small `main`, with empty
type, impl, static and thread-local tables. It contains two explicit axis
returns, then interleaves each decrement with its call before adding the
results. The arena uses a nested conditional and computes both decrements
before its calls. The reference frontend introduces storage scopes and
pointer temporaries. These are structural observations. The comparison
does not establish an ABI adaptation, execution equivalence or DP admission
theorem.

## Trust boundary

The production verifier generates proof obligations over the lowered MIR.
Source parsing, lowering, and translation of the written contract into the
checked AnTT statement are trusted. The replay checks the generated terms,
including the verdict's equality to the code handed on by the verifier.
It relies on the pinned logic, both AnTT kernels and their native nat, char
and string extensions. The full stock verdict caches contain the standard
`Prim.Axiom.ac` and `Prim.Axiom.lem` declarations. The replay permits those
declarations to load and requires empty axiom dependencies for each
selected theorem, contract and quotation. The production compiler receives
no axiom flags and emits no axiom sidecar. The binary MIR export relies on
Rattle's writer, and totality is subject to the model's resource limits.
This run ends at MIR and makes no machine-code claim.
