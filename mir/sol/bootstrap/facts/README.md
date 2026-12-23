# Conservation of BTA facts

[Lib.antt](src/Lib.antt) models a register fact as dynamic or a known
natural number. A dynamic fact admits every word. A known fact admits
only its stated word. A row is either unreachable (admits no concrete
register file) or reachable (each register satisfies its fact). Concrete
words are embedded as natural numbers from 0 through 2⁶⁴ − 1.

The proofs relate these definitions to [B2](../bta/analysis.rt) and
[B1](../semantics/reference.py) as follows.

| Rattle operation | B1 interpretation and AnTT claim |
| --- | --- |
| Entry initialization | Word inputs can vary. Every other register starts at zero. `entry-sound` establishes pointwise coverage. |
| Merge | A fresh target takes the incoming row. Otherwise the join retains a constant only when both sides agree. `merge-existing` and `merge-incoming` prove coverage of both predecessors using `join-left` and `join-right`. |
| Constant and static | A literal denotes its encoded word. A bound word must equal the corresponding B1 static argument. `const-sound` and `static-sound` establish coverage under this binding compatibility condition. |
| Add | On success B1 returns the natural sum, strictly below 2⁶⁴. `add-sound` proves coverage for every successful sum. `overflow-stops` proves that a sum at or above 2⁶⁴ eliminates the successor when both inputs are known. Either dynamic operand leaves a dynamic result on the fallthrough edge. |
| Equality | B1 returns 1 for equal words and 0 otherwise. `equal-sound` covers the result. |
| Load and ordinary call | Every successful result is covered by the dynamic fact, by `dynamic-sound`. |
| Destination update | `write-sound` lifts a result fact to coverage of the updated register row, retaining coverage at other registers. Its operands describe the incoming row, including when a destination aliases a source. |
| Branch | B1 chooses the false target for zero and the true target otherwise. In the model the direction is the zero test, so `true` means the B1 false target. `branch-sound` proves that the concrete choice is admitted. Unknown conditions allow both directions. |
| Emit and jump | The successful step retains every register. The same row coverage applies at fallthrough or the jump target, respectively. |
| Return and refusal | Neither has an ordinary successor in the current frame. The ordinary transfer publishes no row for these instructions. |

The row model assumes validated B1 instructions and indices, normalized
tags and compatible static bindings. The Rattle definition is connected
to the model by inspection of its transfers and row encoding. The proofs
cover successful ordinary single-step transfers and pointwise joins.
A whole-program correspondence would additionally need validation,
worklist and in-place storage invariants, call-summary induction,
and preservation of effect and failure behavior. The fit guard models
the observable overflow behavior of Rattle's unsigned 64-bit addition.
The wrapped sum is irrelevant when the successor is suppressed.

Run from the Mixie root with the sibling Rattle build available.

```sh
mkdir -p out/expanded/temp
PATH="$PWD/../rattle/antt/target/release:$PATH" \
  TMPDIR="$PWD/out/expanded/temp" python3 -B mir/sol/bootstrap/facts/check.py
```

The runner replays the claims in both stock AnTT kernels, checks each
claim's transitive axiom report, and tests a temporary mutation that
incorrectly keeps a known word when joining a dynamic predecessor.
