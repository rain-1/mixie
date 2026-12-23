# Execution and correctness of the complete MIR optimizer

[MixProgram.optimize](src/MixProgram.antt) constructs a successful
execution of the 13-function [optimizer](mvp/analyze.word) on every
admitted packed program that passes the resource checks below. Its
input can contain arbitrary mixtures of dynamic and known tests,
loops, breaks, calls, loads and stores. The theorem predicts the
returned stream before constructing any machine execution.
[LawPipeline.pipeline](src/LawPipeline.antt) proves that the returned
bytes reconstruct the reference optimizer’s exact MIR on all such inputs.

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

## Why the output is correct

[LawProgram.agrees](src/LawProgram.antt) relates the packed planner
to the independent [proof-producing reference pass](src/AIAnalyze.antt).
Given an admitted module, a fitting input image and a budget from 0 to 16,
it constructs a module `qs` and proves all three equations.

```text
ys = MixProgram.output ps b
ys                           ≡ encode qs
ReflectCodec.parse ys        ≡ some qs
map (AI.pass b) (compiled ps) ≡ compiled qs
```

The last equality covers entire MIR function records. It includes every
callee and the ABI. The proof of these equations needs neither an
execution witness nor the stack and visit bounds. Those bounds enter
when we prove the optimizer can *produce* the bytes.

1. [LawWalk.walk](src/LawWalk.antt) inducts on the input code. Each
   [result](src/LawBody.antt) gives the emitted words, their size bound,
   and exact agreement on both the residual MIR body and outgoing
   abstract state. A successful reference traversal is part of this
   claim. The pass cannot satisfy it by falling back on a failed walk.
2. [LawBranch.decide](src/LawBranch.antt) uses the flag written by the
   test. Unknown flags require independent rewrites of both arms and a
   join. For a known flag, [LawSplice](src/LawSplice.antt) proves that
   replacing a live arm's leading zero in the postfix image performs
   MIR append. [LawFold](src/LawFold.antt) proves the closed case too.
   A return or break leaves no edge to the continuation.
3. [LawSearch.agree](src/LawSearch.antt) inducts on the trial budget.
   At every retry, intersection only removes facts. The original entry
   therefore still satisfies the new header. This proves that testing
   just the back edge gives the reference solver's two-edge decision.
   [LawLoop.loop](src/LawLoop.antt) connects each trial to the recursive
   traversal. Exhaustion restores the original body. Success keeps the
   selected body. Both resume the suffix with unknown values.
4. [LawTable.rewrite](src/LawTable.antt) advances the cursor across
   functions, including the two header words each time.
   [LawImage.read](src/LawImage.antt) identifies the resulting stream.
   Codec round-trip then recovers exactly the constructed module.

[LawPipeline.pipeline](src/LawPipeline.antt) combines these results
with the universal importer and optimizer executions. It starts with
an admitted canonical MIR table and the input bounds above, plus the
importer's 30,000-word event limit and word-fit check. For every
returning replay, the proof reads the actual value and final memory.
The parsed optimizer result equals the reference transformation of
the original MIR. [Correctness and simulation](src/LawProgram.antt)
preserve outcomes and transport finite machine executions between
identical endpoints in both directions. `LawPipeline.generated` also
transports later returning calls and caller-bounded paths in both
directions for arbitrary arguments and starting memory.

## A correct residual can fail input admission

[LawExample](src/LawExample.antt) checks this example with both kernels.

```text
input                              optimized
if 1 == 1:                         flag = (1 == 1)
    if x == 0: return x            if x == 0: return x
    else:      return y            else:      return y
return 5
```

The known outer arm always returns. Folding it removes the unreachable
`return 5`. The [input checker](src/ReflectCheck.antt) follows the outer
continuation looking for a final return. It rejects the residual even
though both arms return. [MixedChecks.closed](mvp/abstract/MixedChecks.antt)
proves that the self-optimized machine emits precisely this image.

`LawProgram.unpack` uses the parser on **certified output**. The theorem
proves canonical encoding and exact MIR equality. It gives no authority
to load untrusted words this way. The existing installer continues to
use the stricter decoder. [LawProgram.checked](src/LawProgram.antt)
derives `AI.Checked` whenever that decoder succeeds, without asking for
a separate pass comparison. Re-admission, raw-local layout restoration
and the [native wrapper](STACK.md) remain distinct obligations.

## Self-application

The generated `RunAnalyzer` uses the structural theorem for the first
self-optimization. [Generations.again](mvp/abstract/Generations.antt)
uses it on the returned table and words. At self-budget 3 this produces
the same image on every subsequent fresh-arena generation.
`Generations.verified` gives every positive generation the full MIR
execution and agreement theorem on future fitting clients at any budget
from 0 to 16. `Generations.installed` additionally takes successful
strict decoding of the returned image.

## Reproduce

With the [pinned Rattle tools](README.md#reproduce), run from the project root.

```sh
make -C mir verify
make -C mir execution-test
make -C mir specialize-verify SOURCE=mvp/abstract/relocated.mir BUDGET=3
```

Inspect `out/stack/execution/src/RunMixedClient.antt` for the
prediction, optimizer path, derived agreement, pipeline and installed result.
[MixedChecks](mvp/abstract/MixedChecks.antt) checks the depth boundary,
visit charges, an independent replay and installation after any positive
number of self-optimizations. The [driver](mvp/execution.py) proposes
depths from the postfix tags. The kernels check them against the
source and check the dependency closure of each named conclusion.
