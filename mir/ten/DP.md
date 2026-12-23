# Rolling dynamic programming for eleven Rattle programs

Run the following command at the repository root with the [Rattle
tools](../README.md#reproduce), Python 3.10+, Chez Scheme and GCC.

```sh
make -C mir ten-dp
```

Open [the recursive input](nonadjacent.mir) and the generated
`out/ten-dp/nonadjacent/optimized.mir` side by side. The input reads
two houses, calls itself twice, and compares skipping the first house
with taking it. The output reads each house once in reverse order.
Both programs return the greatest attainable loot. Neither changes the
array or any other word of the arena.

## How Mixie chooses the algorithm

The [driver](../mvp/ten.py) reads the [eleven function tables](README.md).
[DP.propose](../src/DP.antt) runs Mixie's existing [abstract interpreter](../src/AIProgram.antt)
with budget 3, then [recovers](../src/MIRFront.antt) structured instructions.
A second analysis tracks constants and expressions of the form
`input[i] + p − m` through local assignments. It visits both branch
arms, forgets facts at joins, and treats loads and call results as unknown.
It records the two abstract argument values at each recursive call.

| Inferred dependencies | Schedule |
|---|---|
| `(i+1, n−1)`, `(i+2, n−2)` | Scan from the end of the slice, keeping two answers |
| `(x−1, y)`, `(x, y−1)` | Sweep one row at a time, keeping the answer on the left |
| Both grid edges and `(x−1, y−1)` | Save the old northwest cell before overwriting it |

The analysis receives no benchmark name or example data. The array
emitter extracts the empty answer, singleton code and score tree from
the source. [DPArray.capture](../src/DPArray.antt) replaces each return
in those trees by an assignment to local 16. Here are the three MIR
assignments that rotate the window after the score is complete.

```text
(assign 12 (operand (copy 9)))
(assign 9 (operand (copy 16)))
(assign 6 (operand (copy 5)))
```

At the next iteration local 9 is the answer for the suffix just
processed, local 12 is the answer one element further along, and local
6 holds the next element. A separate flag selects the singleton case.
[DPScalar](../src/DPScalar.antt) lets the original [score proofs](../src/TenScore.antt)
justify both returning and resuming the loop. [DPArrayRun](../src/DPArrayRun.antt)
proves the invariant by extending a processed suffix one element at a time.
The scan takes one iteration per element and constant extra space.

[DPGrid](../src/DPGrid.antt) generates a loop over rows. It unrolls
up to 40 column updates into locals 10 through 49 and stops at the
requested width. At column `j`, [DPRow.Window](../src/DPRow.antt)
splits the live row into an updated prefix and an untouched suffix.
The saved diagonal is the old value immediately to the left.
[DPGridRun](../src/DPGridRun.antt) proves initialization, each sweep,
and the return, including zero dimensions. There are `x × y` cell
updates, plus row control and initialization of the fixed workspace.

## What the kernels check

The same call graph can describe different arithmetic. An analysis
proposal alone confers no guarantee. [DPInstall.optimize](../src/DPInstall.antt)
requires a frontend admission proof and checks the **whole source**
against the library of eleven proved inputs. Equality of the encoded
images implies equality of the original MIR via both round trips.
An unmatched admitted program is returned unchanged. The regression
test replaces addition by multiplication in Paths. It proves that the
proposal is identical and the installer refuses that rewrite.

[DPProof](../src/DPProof.antt) checks the computed candidate against
the machine proofs, re-admits it through the frontend and checks for
calls everywhere, including dead arms. The driver also proves exact
equality of every printed function table, including local declarations.
[DPInstall.checked](../src/DPInstall.antt) gives the applicable universal
contract for each installed table. Its core is [DPLaw.Verified](../src/DPLaw.antt).

```antt
pub record Verified (fs gs : List Function) (d : ℕ) (m : Arena) (x y v : ℕ) : Type 1 where
  pub source : O.Checked fs d m 0 x y (post m v)
  pub target : O.Checked gs 0 m 0 x y (post m v)
  pub output : Proof.Output gs
```

Both executions produce the same answer and original arena. The target
needs zero additional callers. Each [Checked](../src/FrameOps.antt)
includes a successful machine execution, safety of reachable states
and a unique answer and final memory for every successful replay.
`DPLaw.transfer` transports an arbitrary previously proved answer
predicate using source replay uniqueness. [DPTen](../src/DPTen.antt)
exports the original optimality and counting contracts for the
generated programs under their benchmark names.

The array theorems require an in-bounds slice of the 65,536-word arena
and [Fits](../src/TenSpec.antt) for intermediate u64 arithmetic, including
losing alternatives. The decoding contract also requires decimal digits.
The grid theorems require `x + y ≤ 40`. Larger grids need a different
workspace or a guard at the call site. The generated MIR assumes the
contract preconditions.

## Work on the shared inputs

The [independent interpreter](../mvp/tree_machine.py) counts each
executed statement in a sequence once. A block and its loop marker
count together. Each repeated test, branch and assignment counts again.
Calls exclude entry into the top-level function. All optimized call
counts are zero. The ratios compare statement counts on the original
Mixie [shared inputs](../mvp/ten_cases.py), independent of CPU timing.

| Program | Recursive calls | Original statements | DP statements | Original / DP |
|---|---:|---:|---:|---:|
| nonadjacent | 3,192 | 37,467 | 263 | 142.5× |
| stair-cost | 3,192 | 39,063 | 278 | 140.5× |
| take-ends-of-pair | 1,972 | 24,135 | 261 | 92.5× |
| segment-products | 1,218 | 15,518 | 257 | 60.4× |
| pair-or-pay | 1,972 | 27,093 | 303 | 89.4× |
| bandwidth-blocks | 1,218 | 16,736 | 283 | 59.1× |
| broken-bridge | 3,192 | 39,441 | 265 | 148.8× |
| tilings-with-holes | 1,972 | 25,121 | 275 | 91.3× |
| decode-digits | 1,972 | 28,313 | 305 | 92.8× |
| paths | 25,738 | 180,170 | 550 | 327.6× |
| delannoy | 13,482 | 88,201 | 340 | 259.4× |

## Reproduction and limits

The certificates live in `out/ten-dp/src/Lib.antt`. Both kernels
recheck 100 named conclusions with no axioms in their dependencies,
using the project's native extensions for naturals, characters and strings.
Negative tests also change the digit threshold and corrupt the answer
rotation. The separate GCC builds are compared with the Scheme
originals on 14,292 cases, then tested on all 82 grid boundary cases,
65,536 houses and a 90-digit decoding.

This is a compile-time AnTT pass over Rattle MIR. The new dependency
analysis and emitters still need to be lowered into the self-applicable
[15-function optimizer](../COMBINED.md). New recurrence families need
new proofs before the installer will accept them. The correctness
proofs end at MIR. The measurements, historical Scheme comparison,
C renderer, GCC and native execution are outside that guarantee.
