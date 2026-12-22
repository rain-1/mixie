# Mixie specializes the branch analyzer it uses

Run `make -C mir analysis-test` from the repository root. Read the
generated theorems in `out/analysis/src/Lib.antt` and the observed handles
in `out/analysis/report.txt`. The driver checks the certificate with
both AnTT kernels before printing the report.

The starting point is a small abstract interpreter **A**. It knows the
outer form of a node and, for a labeled node, its symbol. It can therefore
decide every shape test in one evaluator step while leaving the node's
payload and recursive results available at run time. A is itself written
in the tree language, inside [Mixie M](src/StageWitness.antt) at slot 20.

## What self-application buys us

A normally asks two questions about the program being analyzed. Is this a
branch? Is it a constructor? Feed A its own syntax, specialize for each
possible answer, and the resulting handlers no longer contain those
branch instructions.

```text
generator  = mix(M, M)
compiler   = run(generator, A)
self       = run(compiler, A)
handler(s) = run(self, s)
```

| Shape of s | Specialized handler | What stays dynamic |
| --- | --- | --- |
| Branch | select(here, pair(arg, pair(walkL, walkR))) | The original key, fact and child results |
| Constructor | rebuild(here, pair(walkL, walkR)) | The operator and child results |
| Leaf | here | The original node |

The fold still dispatches by shape. The branch handler still tests the
object program's key. This result is about eliminating the analyzer's
own internal shape tests. No timing improvement is assumed.

[StageAnalysis](src/StageAnalysis.antt) proves the following statements.
Here `prune f p` removes shape tests from p using the representative f.

* `sound` proves that evaluating the pruned step gives the same value as
  the original for **all** environments whenever the node and f agree on
  every key. A child may have a completely different shape.
* `representation` proves `interpret A p f ≡ prune f p` for every tree p
  and fact f. `self-applied` uses the projection theorem with A in both
  positions, giving `handler f ≡ prune f A`.
* `specialized` shows every selected handler has no executable
  `branch` node. Quotes remain opaque. `recursive` proves the fold using
  the three handlers agrees with `prune` for every p and f.

## From 29 packed words to a DP optimization

[AnalysisFixture](src/AnalysisFixture.antt) supplies the original 24 words,
two policy nodes, true and false keys and one constructor representative.
The existing `arg` node represents unknown. The policy is a real program.

```text
branch (symbol 0) walkL (branch (symbol 1) walkR here)
```

[AnalysisRun](src/AnalysisRun.antt) derives twelve linked MIR calls.
Three produce the generator, compiler and self-analysis program. Three
apply the same program separately to representative shapes. Six invoke
the evaluator on the **returned branch handler**, twice per fact.
The driver in the proof sets up each node's arguments with four checked
stores. It uses the actual result of the inner node as the right input
of the outer node. Leaf tokens are already in the initial arena.

| Fact | Returned handle | Word loaded from that run | DP action |
| --- | ---: | ---: | --- |
| True | 13 | 2 | Select the left arm |
| False | 14 | 3 | Select the right arm |
| Unknown | 12 | 1 | Preserve the conditional |

[Phases](src/Phases.antt) uses the self-specialized tree computation in
its ordinary optimizer. The generated `loaded-ok` theorem checks all
three possible inputs using Rattle loads on the respective final blocks.
[AnalysisPolicy](src/AnalysisPolicy.antt) then proves that substituting
those loaded decisions yields exactly the same schedule and compiled
MIR syntax for **every** plan and search budget. For every arithmetic
model and finite input, the schedule preserves the answer and executes
no more conditions than the original scan. This last comparison uses
the [schedule cost model](RECURRENCE.md), which excludes analysis time.

## How far the machine proof goes

[StageLift](src/StageLift.antt) carries the recursive trace depth into
[FrameBudget](src/FrameBudget.antt) for all six linked functions.
[Solo](src/Solo.antt) proves that a single thread sees every prior access
in its history, so loads and stores satisfy Rattle's race checks.
[SoloSteps](src/SoloSteps.antt) schedules actual machine transitions.
Every state along the successful path has a bounded caller list.
The theorem gives the returned value and exact final memory just before
the final halt, then a halt with that value and an empty event trace.

Each [invocation](src/StageRun.antt) in this example and the
[projection demo](PROJECTIONS.md) starts a fresh single thread on a
supplied writable block. The search uses depth 48, giving at most 49
caller entries including the initial return continuation. The bound is
sufficient for these witnesses. It is neither a minimum nor a count of
native stack bytes. Rattle also permits denial of the first frame, for
which the proof gives a separate path to a stack-overflow abort.

The negative checks swap a policy arm, corrupt a packed child link,
lower the claimed depth without changing the witness, and use the wrong
run's result. Each must fail at its corresponding theorem.

## Remaining work

[Simultaneous transfer](TRANSFER.md) now runs as Mixie tree code and
agrees with `Phases.next`. The branch analyzer above can specialize the
transfer's own syntax and the [bounded search controller](SEARCH.md).
It also specializes the [expression rewriter](REWRITE.md), which
reports whether a rewrite removes conditionals. The [unified path](UNIFIED.md)
combines search success with the savings bit inside Mixie. The outer
driver and startup-prefix construction still live in AnTT.

The calls above share certified bytes through a proof-level driver.
A single MIR driver, initial placement of the arena, general resource
bounds and verified native execution of this chain are still open.
The [native packed evaluator](PACKED_NATIVE.md) verifies the loader and
recursive calls for a closed tree example. Equality of emitted
MIR alone cannot establish that the lowering implements the source
recurrence. The [recurrence proof boundary](RECURRENCE.md) still applies.
