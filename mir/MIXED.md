# A structural execution proof for the complete MIR optimizer

[MixProgram.optimize](src/MixProgram.antt) constructs a successful
execution of the 13-function [optimizer](mvp/analyze.word) on every
admitted packed program that passes the resource checks below. Its
input can contain arbitrary mixtures of dynamic and known tests,
loops, breaks, calls, loads and stores. The theorem predicts the
returned stream before constructing any machine execution.

For example, consider [mixed.word](mvp/abstract/mixed.word). An unknown
test selects between two arms. The first contains a loop, a known
true test, another loop and a known true test that breaks. The other
arm folds a known false test. At budget 3 both arms shrink. The outer join must
still see both results, and the store after the break must never run.

| At budget 3 | Input words | Returned words | Branches before → after |
|---|---:|---:|---:|
| [Two loops and a break](mvp/abstract/mixed.word) | 114 | 94 | 4 → 1 |
| [Retry after losing a fact](mvp/abstract/retry.word) | 104 | 95 | 2 → 1 |
| [Early return](mvp/abstract/early.word) | 50 | 31 | 1 → 0 |
| [The optimizer itself](mvp/analyze.word) | 2,743 | 2,743 | 51 → 50 |

Branch count and image length measure different things. A folded
test still writes the comparison result. Removing a conditional can
leave the number of packed words unchanged.

## The statement

For either linked table `fs`, an input module `ps`, a trial budget
`b` and an extra caller allowance `d`, the main theorem has this form.

```text
Check.valid ps = true
length (encode ps) ≤ 16000             all input words fit u64
b ≤ 16                                 16400 + 64 × d ≤ 32512
MixTable.fits-all ps d = true          MixProgram.enough ps b = true
───────────────────────────────────────────────────────────────────
P.analyzer fs (4 + d) b (encode ps) (MixProgram.output ps b)
```

[Admission](src/TransferAdmission.antt) supplies the local instruction
and comparison contracts. The original and self-optimized tables have
separate checked links for [split](mvp/abstract/Forks.antt) and
[repeat_loop](mvp/abstract/Control.antt). No hypothesis asks for an
execution, a terminating client, a proposed result or a successful
search. Client calls are instructions to analyze. Mixie never has to
run the client to optimize it.

The [producer contract](src/MIRProducer.antt) starts with the packed
input at word 1. It gives a returning Rattle machine path with bounded
call depth, safety of reachable states under the existing machine
contract, and unique return value and full memory on every finite
returning replay. A machine can still deny a stack reservation.
[Readback](src/MixProgram.antt) proves that reading from the returned
cursor through word 65535 in the actual Rattle byte block gives exactly
the predicted words.

## How the recursion closes

[MixPlan.plan](src/MixPlan.antt) computes the outgoing abstract state,
an image indexed by output address and a visit charge. It cuts the
postfix input by source lengths. Each new segment starts at the
previous result's cursor. This matters when an earlier rewrite has
changed length.

[MixWalk.walk](src/MixWalk.antt) proves the model correct by induction
on the source tree. Its [invariant](src/MixSpec.antt) quantifies over
every starting arena with the same input and budget, a represented
clean frame, the specified cursor, no error and sufficient quota.
Children can therefore start in memory that still contains an earlier
trial's writes. The induction also proves a size bound and the
presence of a final zero on every live result.

| Case | What the proof establishes |
|---|---|
| [Instructions and exits](src/MixLinear.antt) | Transfer the facts, copy the operation and resume. A live break clears the normal edge. On a dead edge the walker copies the remaining subtree unchanged. |
| [Dynamic split](src/MixDynamic.antt) | Walk the first arm, protect its frame through rotation, walk the other arm from the same input facts at the new cursor and join the answers. |
| [Known test](src/MixFold.antt) | Preserve the comparison, walk the selected arm and skip its sibling. A live arm gives up its final zero for the continuation. A closed arm signals the caller to scan past the continuation without emitting it. |
| [Loop](src/MixLoop.antt) | Instantiate the body induction at every updated header. Bound the chosen output through all retries. A stable trial wins, and exhaustion restores the original body. |
| [Whole table](src/MixEntry.antt) | Initialize the arena, emit each function header, clear its frame, run the walker, thread the cursor and remaining quota into the next function and return the final cursor. |

### Why the original length bounds peak output space

A body in source interval `(j, i]` with output mark `p` needs at most
`i − j` words below that mark. Its final cursor is at least
`p − (i − j)`. For a known test the standalone comparison is two
words longer than the old header. The skipped sibling and the
continuation each occupy at least one source word. That pays for the
larger header even while the selected arm is running. On a live
result, trimming its final zero restores the space needed for the
continuation. On a closed result the continuation is skipped.

Every loop trial reuses its saved mark. The body bound applies again
after each rewind, including when a short speculative result is
replaced by the original body. [Image composition](src/MixImage.antt)
protects the already committed suffix throughout.

### Two independent resource checks

* **Nesting.** Each descent into an arm or loop body reserves two
  additional callers and at most one 128-word frame. A continuation
  stays at the same depth. From frame 16400 this permits 125 nested
  levels. The shape check conservatively counts both arms and dead
  subtrees, so failing it does not prove execution impossible.
* **Visits.** Every function 12 entry spends one visit. A loop charges
  every attempted walk, even one whose image is discarded. The sum
  across all functions must fit 65,536. In the retry example the
  planner charges 1, 4 and 8 visits for budgets 0, 1 and 2. At budget
  1 the final image is unchanged even though three additional calls
  have consumed quota.

## Self-application and the remaining semantic proof

The generated `RunAnalyzer` uses the structural theorem for the first
self-optimization. [Generations.again](mvp/abstract/Generations.antt)
uses it on the returned table and words. At self-budget 3 this produces
the same image on every subsequent fresh-arena generation.
`Generations.mixed` gives each positive generation the universal
execution theorem for future fitting clients at any budget from 0 to 16.

**Execution and semantic preservation have separate proofs.** The
universal execution theorem identifies the output with the packed
planner. [MixProgram.pipeline](src/MixProgram.antt) additionally takes
`AI.Checked` for that output. The kernels discharge this condition
for each generated installation against the [reference pass](src/AIProgram.antt).
That gives preservation of outcomes and machine executions in both
directions. The general derivation of this condition for every mixed
input remains open. It needs a decoding theorem for the planner's
spliced streams and agreement of loop candidates with the reference
solver. The [native wrapper](STACK.md) also has independent relocation
and launch obligations.

## Reproduce

With the [pinned Rattle tools](README.md#reproduce), run from the project root.

```sh
make -C mir verify
make -C mir execution-test
make -C mir specialize-verify SOURCE=mvp/abstract/relocated.mir BUDGET=3
```

Inspect `out/stack/execution/src/RunMixedClient.antt` for the
prediction, optimizer path, pipeline and installed result.
[MixedChecks](mvp/abstract/MixedChecks.antt) checks the depth boundary,
visit charges, an independent replay and installation after any positive
number of self-optimizations. The [driver](mvp/execution.py) proposes
depths from the postfix tags. The kernels check them against the
source and check the dependency closure of each named conclusion.
