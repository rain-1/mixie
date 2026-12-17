# Easy for whom?

A recursive program explores every increasing subsequence to find the
one with greatest squared weight. On twelve increasing items the compiler
cuts the work from **487,341 to 1,810**. The first evaluation also
exposed a 234× slowdown on a much simpler subsequence check. The
[compiler now proves when it can skip the table](#when-the-table-hurts)
and brings that program below the cost of the original.

This benchmark puts **60 new problems** next to [the original
160](COMPLEXITY.md). Each tier has 20 new problems. The original 160
include all three examples used to train the [symbolic teacher](TEACHING.md).
The 60 were new to that teacher. Since then we have used failures in both
cohorts to design [new compiler analyses](DERIVED.md). The current scores
measure progress on visible examples.

[See all 220 results and open any source](challenges/tiers/SCORES.md) ·
[Inspect the raw counts](challenges/tiers/baseline.scm)

## All 220

The [counterexample-guided search](REFINEMENT.md) generated six plans
for the 14 programs left open by the [lifetime pass](LIFETIMES.md).
It won on three Hard problems. At that stage the [other 214 rows](challenges/tiers/before-event-history.scm) matched the
[191-win run](challenges/tiers/before-refinement.scm), including both
growth streams. The [isolated report](reports/refinement/REPORT.md)
compares the new schedules with caching every call, and applies the
same search to its own Scheme selector.

| Difficulty | Tasks | Wins with lessons before refinement | Current wins from compiler passes | Current wins with lessons |
| --- | ---: | ---: | ---: | ---: |
| Easy | 67 | 55 | 50 | **55** |
| Medium | 108 | 97 | 95 | **97** |
| Hard | 45 | 39 | 41 | **42** |
| **Total** | **220** | **191** | **186** | **194** |

Of 212 generated programs, 210 met the growth targets. Sixteen of
those tied or lost on cost. Two missed a growth check and eight
had no plan. [Compare all eight benchmark runs](reports/tiers/REPORT.md).

### When a position suffices

The [event emitter](teaching/events.ss) records the matched item and the
earlier index at each position. A checked first-match lesson can drop this
history when the answer ignores the item. The map still supplies the rank
and a counter gives the suffix length. Later matches need the earlier index.

On the shared inputs this reduces repeat-distance from 32,483 to 27,673
work units and stock-span from 23,349 to 17,986. The original stock-span
scan still wins at 4,471. All other 218 rows match the [refinement run](challenges/tiers/before-event-history.scm).

## The new 60

A **win** requires correct answers, work growth within the target on
both input streams, and less work than the original at the shared size.
Every program stays in the denominator, including declines.

| Difficulty | Base wins | Wins with lessons | Correct but no saving | Growth miss | Declined |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Easy](challenges/tiers/easy.scm) | 13/20 | **15/20** | 3 | 1 | 1 |
| [Medium](challenges/tiers/medium.scm) | 17/20 | **18/20** | 0 | 1 | 1 |
| [Hard](challenges/tiers/hard.scm) | 19/20 | **19/20** | 0 | 0 | 1 |
| **Total** | **49/60** | **52/60** | **3** | **2** | **3** |

The last three columns describe the compiler with lessons. It generated
57 programs that passed the answer checks. Of those, 55 met the
growth target and 52 also saved work. Compiler passes supplied 54
plans, met 52 targets and won on 49.
The saved library produced three additional wins without training or
model calls during evaluation.

| Lesson win | What the program asks | Original work | Generated work |
| --- | --- | ---: | ---: |
| right-champions | Maximum strictly to the right of every item | 75,802 | 11,233 |
| until-zero | Length of the nonzero run at each position | 104,954 | 11,681 |
| twice-caught | Second later value below each item | 103,034 | 28,054 |

The first two reuse a description of a helper's answer on each
suffix. The third adapts a rule learned on second-greater to the opposite
ordering. The teacher had no example of a program that builds its answer
by repeatedly traversing an **output** list. Running balances, reversal
and moving zeros all use that pattern. The new base compiler now solves
all three by [composing list transformations](lisp/derived/lists.ss).

The new Hard cohort went from six wins to nineteen. The additions
include tree cameras, weighted tree matching, affine gaps, the sum of
slice minima, shortest signed slice, adjacent-swap edits and all three
interval recurrences. Increasing paths remains open.

## Reproduce it

From the repository root with GNU Make and Chez Scheme, run

```sh
make tiers
make tiers COHORT=new TIER=hard
make tiers CHALLENGE=is-subsequence
make tiers-test
```

The first command measures everything from source. Choose `new` or
`legacy` for `COHORT` and `easy`, `medium` or `hard` for `TIER`.
Omit either to include both cohorts or all three tiers. Selecting a
challenge by name prints its input program and any generated code.
A full run writes `out/tiers/results.scm`, `out/tiers/SCORES.md` and
`out/tiers/REPORT.md`.
A filtered run writes only `out/tiers/selection-results.scm`.

The last command recomputes each outcome from the measured costs and
compares the whole run and report with this snapshot. It checks the
[157-win run](challenges/tiers/before-derived.scm) against the
three original archives and the [first tiered run](challenges/tiers/before-demand.scm),
then verifies exactly which rows changed in each subsequent run.
Use the first command for new compiler work, where changes to the
snapshot are expected. The original `-f challenges/tiers/Makefile`
commands still work.

## How we assign difficulty

These are original LeetCode-style exercises with local ratings. The tier
describes the reasoning a programmer needs to meet the target, independent
of how long the naive source runs or which passes support it.

| Tier | Typical efficient approach | Examples |
| --- | --- | --- |
| Easy | One scan, one frequency table, a basic traversal or a short fixed recurrence | Reverse a list, count broken-bridge routes, answer membership queries |
| Medium | Combine two summaries, design a sliding window, use a stack or derive a small dynamic program | Products excluding self, longest balanced slice, asymmetric edit costs |
| Hard | Derive a less obvious invariant, coordinate multiple states or discover an interval, graph or ordered dynamic program | Optimal adjacent merges, affine gaps, tree cameras, weighted chains |

The [legacy ratings](challenges/tiers/legacy.scm) are retrospective.
The new exercise files contain their specifications, input profiles,
targets, shared sizes and naive Scheme. The compiler sees only the
Scheme source. The authors knew the existing compiler and deliberately
included both familiar structures and missing capabilities. Related
variants make this a diagnostic set. Its scores cannot estimate performance
on a random sample of programming problems. The earlier generated 20/80
[transfer trial](TRANSFER.md) stays separate.

## How scoring works

1. Run the compiler through the lifetime passes, then the four
   [saved lessons](teaching/first/library.scm) in order, then the new
   counterexample search. Stop at the first accepted plan, even when
   it loses. Both the lab and the benchmark use this [dispatch order](teaching/compiler.ss)
   when lessons are installed. The base columns count selected plans
   from compiler passes. The combined columns also count selected
   lessons. A separate run with the library removed could select
   different plans for those rows.
2. Check even declined originals. The 60 new programs have **8,584
   small-input checks** including repeated cases, deterministic samples,
   hand-picked edge cases and exhaustive tiny alphabets or tree shapes.
   A separate [Chez implementation](challenges/tiers/answers.ss) checks
   each against the [memoized evaluator](challenges/oracle.ss) and guest
   execution. For example, the burst-chain oracle tries every possible
   first removal while the source chooses the last removal. Any mismatch
   or unexpected compiler error stops the run.
3. Measure the original and generated programs on the same structured
   input of the indicated size. Each work unit is a guest-machine
   transition or a charge from the collection meter. Query workloads
   include index construction and a whole batch of requests. Work ratios
   exclude compilation and do not measure elapsed time or integer bit cost.
4. Check generated answers and work at sizes 32, 64 and 128. The new
   tasks and the 140 arena tasks use a structured stream and a deterministic
   mixed stream. The original 20 pilot tasks retain one stream and their
   independent size formulas. Other scaled answers come from the memoized
   evaluator, except the three branching tasks, which use separately
   derived projections or moments checked against small enumerations.
5. Both doublings must stay at or below 2.3× for linear, 2.7× for
   n log n, 4.6× for quadratic and 9.2× for cubic targets. These finite
   checks can catch regressions but cannot prove an asymptotic bound.
   A plan that passes growth and ties or loses at the shared size gets
   `no-saving`. A plan over budget gets `growth-miss` even if it saved work
   at the small size.

Each raw row stores the name, cohort, tier, family, input profile, growth
target, shared size, original and generated work, compiler origin, plan
kind, outcome, small-case count and lists of sweep costs, in that order.
Missing plans have no generated work or sweeps. Input sizes count list
items, internal tree nodes, edges or rows. Grid sweeps use two lists of
size n. Batch sweeps use n requests. The pilot subsequence count uses
lengths 2n and n.

## When the table hurts

The [first run](challenges/tiers/before-demand.scm) exposed a regression on
[is-subsequence](challenges/tiers/easy.scm). The old compiler treated two
possible recursive directions as a reason to fill a rectangle. Each
decision actually takes just one direction. The new [demand analysis](lisp/structural/demand.ss)
proves that bound from the equations. Both backends follow the selected
path. The source, inputs, growth thresholds, saved lessons and work meter
are unchanged. The failing program was known when we designed the fix.

| Disjoint lists | Old grid | Single path |
| ---: | ---: | ---: |
| 32 | 155,078 | 1,470 |
| 64 | 598,726 | 2,910 |
| 128 | 2,352,326 | 5,790 |

Run `make demand-test` to compare both generated schedules with the original
on three kinds of equal-length input, including a case that changes both
cursors at every step.

| Input at n = 96 | Original | Old grid | Single path |
| --- | ---: | ---: | ---: |
| Disjoint | 5,699 | 1,331,142 | 4,350 |
| Mixed | 5,819 | 1,331,142 | 4,750 |
| Identical | 6,266 | 1,331,142 | 6,261 |

The old grid used **306×** as much work as the new code on the shared
disjoint input. The new code uses **23.7% less** than the handwritten
scan. On identical inputs it essentially ties the original.

That change alone brought the base compiler from 144 to 145 wins and
the compiler with lessons from **156 to 157**. At that point 49 programs
still had no plan. Every row other than is-subsequence stayed the same,
including asymmetric edit at 1,377,567 original versus 10,938 generated
units. The [subsequent analyses](DERIVED.md) retained those results. The [structural walkthrough](STRUCTURAL.md#when-one-path-is-enough)
shows why its recurrence still gets a table.
