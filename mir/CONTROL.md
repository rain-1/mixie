# Known branches, loop retries and rollback in Rattle MIR

Functions 10 and 11 of the [optimizer](mvp/analyze.word) now have proofs
from entry to return for known tests and live loops. These proofs run
the linked MIR, including its memory operations and recursive calls.
They apply to both the seed table and its self-optimized copy.
[Control](mvp/abstract/Control.antt) checks the two versions of function
11, including the profiling branch that disappears on self-application.
[Forks](mvp/abstract/Forks.antt) links function 10.

The key question is what happens to output that the optimizer has
already written when it discovers that an assumption was too strong.

## An example that needs rollback

In [retry.word](mvp/abstract/retry.word), the variable `k` enters a
loop with value 7. The body tests `k == 7` and `1 == 0`, then sets
`k = 8`. The first trial folds both tests. Keeping that result would
make every iteration behave like the first. Joining the back edge
with the entry state loses the fact about `k`.

| Trial budget | Trials | Fallbacks | Result |
|---|---:|---:|---|
| 1 | 1 | 1 | The optimizer rewinds and restores all 104 original words, including both branches. |
| 2 | 2 | 0 | The second trial keeps the test of `k` and removes the constant test. |
| 3 | 2 | 0 | The stable 95-word result needs no third trial. |

[Rollback](mvp/abstract/Rollback.antt) checks the complete pipeline at
budget 1, the counters at budgets 1 and 2, and rejection of the original
image as the budget 2 result. The generated `RunRetry` checks the
installed result at budget 3. The host also runs the optimized client
on inputs (0, 2), (1, 2) and (3, 2), obtaining 2, 5 and 29.
[early.word](mvp/abstract/early.word) exercises a different exit. A known
true test returns immediately, so the subsequent store must disappear.

## The common recursive contract

[RewritePatch](src/RewritePatch.antt) describes a walk by its outgoing
abstract state, its output image and an upper bound on visits. The
arena grows **backwards** from word 65536. For a saved mark `p` and a
returned cursor `low`, the result occupies exactly `[low, p)`.

* `Shows` checks the physical cursor at 16384, the output bounds and
  every word of that interval. Input and output lengths can differ.
* `Keep` preserves the input, lower frames, previously saved suffix,
  trial budget and error flag. The visit quota at 16390 can fall by
  at most the charged cost. Discarding an attempt still costs visits.
* `Child` requires a function 12 path for **any** arena meeting the
  starting conditions. Its result gives the lower source boundary,
  a clean represented frame, `Keep` and `Shows`. This lets the next
  trial start in the actual memory left by the previous one.

A rewind restores the cursor. Stale words below it may remain in
memory. Every new candidate must establish its full interval again.
The proof never needs zero-filled output space.

## Function 10 · Fold a known test

[FoldEntry.run](src/FoldEntry.antt) handles both truth values.
[FoldHeader](src/FoldHeader.antt) proves the exact emitted instruction
`[opcode, 9, operands…, 8, 3]`. It retains the comparison's write to
Boolean local 3. [FoldArm](src/FoldArm.antt) uses the subtree scanner
to skip the unselected arm and walks the selected arm with the known
fact in its frame.

[FoldFinish](src/FoldFinish.antt) proves the interface to the enclosing
walk. For a live result it removes the terminal zero by advancing the
cursor one word and returns the source boundary `j`. The continuation
can then occupy that position. For a closed result it keeps the whole
image and returns `j + 32768`, telling the caller to skip the continuation.
The latter case covers returns and breaks.

## Function 11 · Retry a loop

[TrialEntry.run](src/TrialEntry.antt) decodes and copies the loop header,
saves the mark and reads the trial budget at 16385. [TrialLoop](src/TrialLoop.antt)
proves execution by induction on the remaining budget. The main entry
point caps this budget at 16.

1. [TrialStep](src/TrialStep.antt) increments the profiling counter,
   clones the header into the frame at `s + 128`, evaluates the test,
   walks the body and checks the error flag.
2. [TrialDecision](src/TrialDecision.antt) uses the actual merge bit.
   A back edge included in the header accepts the candidate. Otherwise
   the optimizer joins the states, restores the mark, decrements the
   local budget and tries again.
3. [TrialEnd](src/TrialEnd.antt) handles zero remaining trials, including
   zero at entry. It counts a fallback, locates the original body and
   emits it over the speculative output. Both acceptance and exhaustion
   clear the outgoing facts to top.

[TrialPlan.solve](src/TrialPlan.antt) predicts the image, state and
visit charge. [TrialAgreement.agrees](src/TrialAgreement.antt) follows
the reference solver's [trace](src/MIRSearch.antt). Given agreement for
the original body, each candidate image and its back edge, it proves
agreement for the image ultimately selected through any number of retries.

## Which executions follow from the input?

[ControlStructural.fold and repeat](src/ControlStructural.antt) supply
the recursive paths using [RewriteChild](src/RewriteChild.antt).
They require well-formed spans and transfer contracts, a clean represented
input frame, no error, and sufficient arena space, visits and callers.
Neither asks for a successful replay or a guessed final result.

* For a fold, the selected arm must pass [fits](src/ForkTree.antt) in
  the refined state. Its encoded length bounds the additional space
  below the mark and the visit charge.
* For a loop, the child frame must fit and the body must pass that
  check for every clean header after the predicate update. Straight-line
  bodies satisfy the shape check by `linear`. Reserve the original body
  length below the mark and pay the sum of attempted body charges.
* With child nesting allowance `d`, each entry uses at most `4 + d`
  additional callers. [Checked](src/FrameOps.antt) gives a successful
  path, reachable-state safety and agreement on the value and complete
  final memory of every returning replay. The machine can still refuse
  a stack reservation.

**Remaining work.** The structural child currently covers the
[existing traversal fragment](BRANCHES.md). The retry example mixes
folds and loops and uses bounded execution for the whole table. A
general theorem still needs a single induction for function 12 over
mixed nesting, including continuation splicing and agreement of each
candidate with the reference pass. It must derive peak space, frames,
callers and visits from the input and carry the variable-length image
through function 0. [Native launch safety](STACK.md) is separate.

## Reproduce

With the [pinned tools](README.md#reproduce), run from the project root.

```sh
make -C mir verify
make -C mir stack-test
make -C mir execution-test
```

The generated modules live in `out/stack/execution/src/`. The
[driver](mvp/execution.py) rechecks named conclusions and their
dependencies with both kernels.
