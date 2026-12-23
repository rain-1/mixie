# Recursive branches and repeated self-optimization

The [13-function optimizer](mvp/analyze.word) can now be proved to
finish on a class of nested MIR programs using only properties of its
input. The proof covers both branches of a dynamic test, the join of
their abstract states, and everything that follows. The driver applies
it automatically to eligible clients, including [this recursive function
with a store](mvp/abstract/recursive.mir).

A separate [induction over generations](mvp/abstract/Generations.antt)
proves that repeated self-optimization at budget 3 stabilizes after the
first pass. Every subsequent optimizer inherits the client theorem.

## Why the branch proof changed the executable

In [the regression](mvp/abstract/nested.word), the key facts are

```text
if x == 0:                   k = 8
else if y == 0:              k = 7
else:                        k = 7

if k == 7:                   result = 1
else:                        result = 2
```

For unknown inputs the outer join must forget the value of k. The
previous implementation left the first arm's answer in the frame that
the second arm reused for its nested test. It incorrectly inferred a
constant 7 and removed the last decision. That candidate had 79 words
and two branches. An exact check against the reference pass would reject
it. The corrected optimizer keeps all 89 words and three branches. The
four executable tests cover both values of each input in {0, 1}.

[Host regressions](mvp/frame_tests.py) also vary the tree assigning k
in a reused arena filled initially with nonzero bytes. Among all 256
assignments of 7 or 8 to eight leaves, exactly two allow the final
test to fold. Two alternating nesting patterns exercise each depth
from 1 through 126. That gives 508 tests per analyzer, separate from
the universal MIR proof.

The fix makes the ownership rule explicit. The frame at s belongs to
the parent. Each child may use memory from s + 128 up to the output
region. The state after the comparison is u.

| Stage | Parent at s | Child at s + 128 |
|---|---|---|
| Clone before first walk | u | u |
| First walk returns | u | first answer |
| Swap before second walk | first answer | u |
| Second walk returns | first answer | second answer |
| Merge | join of first and second answers | second answer |

[ForkSwap.rotate](src/ForkSwap.antt) proves three actual clone calls
using words 32640 through 32767 as temporary storage. The highest
permitted frame base is 32512 and a frame occupies 128 words. Output
starts at or above 32768. The temporary has no live contents across
calls to walk, so every level can use it. [ForkArms.run](src/ForkArms.antt)
proves that both results reach the merge, even when either arm returns
early or uses nested frames. No extra frame per level is needed.

## Exactly which inputs qualify

[ForkTree.tables](src/ForkTree.antt) is a Boolean test on the source
and an extra caller allowance d. Start every function with unknown
arguments. Execute each instruction's abstract transfer. Each reachable
branch must have an unknown predicate. Analyze both arms from the
post-comparison state and feed their join to the continuation. A live
loop or break fails the test. An unreachable suffix can contain any
admitted syntax because the walker copies it without analyzing it.
Calls, including self-calls, use the usual abstract transfer. The
optimizer traverses the client's syntax without running the client.

For [ForkProgram.pipeline](src/ForkProgram.antt) the complete contract
is, in abbreviated notation,

```text
Admitted(p, xs)                         canonical MIR and packed image
count(p) ≤ 30000, fits(encodeWire(p))   importer capacity and u64 words
length(xs) ≤ 16000, fits(xs)            optimizer capacity and u64 words
tables(program(p), d), b ≤ 16           branch, frame and budget checks
──────────────────────────────────────────────────────────────────────
Pipeline(seed, optimizer, p, importDepth(p), 4 + d, b, xs, xs)
```

[The link proofs](mvp/abstract/Forks.antt) check the actual MIR bodies
for both the original and the self-optimized tables, including the
[complete split function](src/ForkCode.antt). The theorem supplies
successful Rattle paths for both producers from initialized arenas.
Every finite returning replay agrees on the return value and the
entire final memory. The optimizer returns cursor 65536 − length(xs)
with exactly xs in the suffix. The [pipeline](EXECUTION.md) recovers the
program from those bytes and preserves outcomes and finite executions
in both directions. The reachable-state invariant allows Rattle to
refuse a stack reservation.

**Why the result is unchanged.** This fragment exercises the states
where no live test can be eliminated. [ForkIdentity.body](src/ForkIdentity.antt)
proves agreement on outgoing facts and code with the independent
reference traversal, for either loop solver. It uses [instruction
transfer](src/ForkMatch.antt), [branch recognition](src/ForkChoice.antt)
and [dead code](src/ForkDead.antt). The execution proof constructs the
writes of the actual optimizer. Neither a proposed output nor a
successful client replay is required as a premise.

## How the bounds are proved

* [ForkFlow](src/ForkFlow.antt) tracks the input, all lower caller
  frames, the existing output suffix, the newly written slice, the
  cursor, the error word and the visit counter. A walk consuming the
  interval (j, i] spends at most i − j visits. Its body loop has one
  fewer visit available after the entry charge. No speculative output
  is needed in this fragment.
* [ForkSlice](src/ForkSlice.antt) separates the postfix intervals.
  [ForkSplit](src/ForkSplit.antt) emits the header and runs the two
  children. [ForkWalk](src/ForkWalk.antt) resumes the continuation.
  [ForkBlock](src/ForkBlock.antt) proves the induction and
  [ForkBegin](src/ForkBegin.antt) discharges the entry guards.
* A nested arm adds two callers through walk → split → walk. The
  continuation reuses the parent depth. The bound is 4 + d additional
  callers, or 5 + d including the root. The driver conservatively uses
  twice the total branch count, capped at 250, for d. The kernel checks
  the resulting source condition independently.
* [FrameLimit](mvp/abstract/FrameLimit.antt) proves 125 nested unknown
  tests succeed with d = 250. At 249 the caller test fails. A 126th
  level would need frame base 32528 and fails even with d = 270. A
  separate replay proves that this 1,020-word admitted input actually
  sets the error word and returns zero. This also rules out a success
  certificate at any other search depth for that invocation.

## What repeats indefinitely

[MIRGenerations.Generation](src/MIRGenerations.antt) starts with the
original optimizer and its own packed input. Each successor runs the
parent table on the parent image in a fresh arena. It takes the next
image and table from the bytes and cursor of the actual return.

The kernels check two concrete executions at budget 3. The first
removes one profiling decision (51 → 50). The second runs the returned
table on its own 2,743 words and returns exactly those words. From these
two executions [Generations](mvp/abstract/Generations.antt) proves

* `initial` identifies generation zero with the actual words and
  table recovered from every returning replay of the rebuilt importer.
* `exists` constructs a returning history for every positive number of
  passes.
* `stable` proves that every such returning history gives the same
  function table and exact packed words.
* `client` proves the pipeline for each such table and any eligible
  client, including clients supplied later at any budget from 0 to 16.
* `reuse` transports returning executions and caller-bounded paths in
  both directions between the original and every positive generation.
  This covers arbitrary later invocations, including loops, with the
  same final memory. It requires an execution to transport.

This result fixes the seed, configuration, self-input and self-budget.
It permits arbitrarily many finite repetitions. The two base executions
use bounded proof-producing evaluation because the optimizer itself
contains loops and foldable predicates. [The control proofs](CONTROL.md)
cover folded arms and repeated trials with rollback at the two function
boundaries. General success still needs an induction over mixed nesting
and resource bounds for the entire table. Relocation and launch safety for the
[native wrapper](STACK.md) are separate obligations.

## Reproduce

With the [pinned tools](README.md#reproduce), run from the repository root.

```sh
make -C mir verify
make -C mir abstract-test
make -C mir execution-test
make -C mir specialize-verify SOURCE=mvp/abstract/recursive.mir BUDGET=3
```

Inspect `out/stack/execution/src/RunNested.antt` and
`out/stack/custom/execution/src/RunClient.antt` for the applications
of `Forks.generated` through installation. Clients outside the
structural fragment continue to use [bounded execution](EXECUTION.md).
