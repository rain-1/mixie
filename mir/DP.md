# Verified dynamic programming from Mixie

Give Mixie a recursive Scheme definition over a list. It discovers what
to remember about the suffix, Rattle checks the proposed state invariant,
and the Words backend compiles a backwards loop. The optimizer sees
the source, with no supplied state variables or recurrence templates.

The [Rattle recurrence language](RECURRENCE.md) also accepts named
recursive equations directly. Both paths now share a verified abstract
interpreter that specializes startup steps and the main loop.
[Mixie compiles the simultaneous transfer](TRANSFER.md) for each plan
and reuses it to advance the vector of known and unknown facts.
[The bounded search](SEARCH.md) runs inside one Mixie tree program
and returns the earliest stable depth and vector, or exhaustion.
[Mixie's rewriter](REWRITE.md) computes the updated expressions and a
bit indicating whether a conditional disappeared. Both frontends use
this result to decide whether to specialize and to build each phase.

## Reproduce

Use the full Mixie repository with [the pinned Rattle checkout](README.md#reproduce),
Chez Scheme, Python 3.10+, Make and GCC on x86-64 Linux. Run from the
Mixie root. As in the rest of the lab, use trusted Scheme input.

```sh
make -C mir tools
make dp CHALLENGE=stair-cost
out/dp/stair-cost/compiled 10 15 20
python3 -B mir/dp/checks.py out/dp/stair-cost 10 15 20
make dp-test
```

Both example commands return 25. This [staircase problem](../challenges/min-stairs.scm)
starts at step zero. You pay 10 and can jump to the step costing 15
or 20, or jump off the end if close enough. The cheapest path pays 10
then 15. Use `make dp` for the whole family without the additional fault
injection and machine replay tests. A full run writes `out/dp/report.json`.
Single-task reports go under the corresponding task directory.

To try a new recurrence, put one definition or a single `begin` of
definitions in a file. For example, save this as `out/reward.scm`.

```scheme
(define (rest-day tasks)
  (if (null? tasks) 0
      (max (rest-day (cdr tasks))
           (+ (* (car tasks) (car tasks))
              (if (null? (cdr tasks)) 0 (rest-day (cddr tasks)))))))
```

```sh
make dp-file DP_SOURCE=out/reward.scm
out/dp/custom/compiled -3 4 5
python3 -B mir/dp/checks.py out/dp/custom -3 4 5
```

Both return 34. The command checks 40 small lists against the original
Scheme and tests 62 additional inputs with the signed word model.
Use the executable only after a successful build. A failed rebuild can
leave an earlier executable in place. The Python runner executes the
exported updates with arbitrary-precision integers. It assumes the
proposal has already been checked.

The supported source language is the unary integer list fragment of
[Mixie's equation frontend](../lisp/domains/recursive-source.ss), including
earlier helpers, finite static modes, list guards, arithmetic, comparisons,
min and max. Recursive calls drop at least one list element. The native
CLI accepts up to 256 signed 64-bit inputs, including the empty list.
Constants must fit a signed word. The state and scratch registers must
fit in 64 locals. The native loop uses two's-complement wrapping at
each arithmetic operation and signed comparisons. Overflow before a
comparison can change control flow.

## What the proof checks

For stair-cost, let C(xs) be the original answer. Mixie discovers two
slots. The first is C(xs). The second is zero on an empty list and
C(tail xs) otherwise. Both start at zero. On prepending a fee x, the
two new slots are computed from the **old** pair.

```text
new[0] = x + min(old[0], old[1])
new[1] = old[0]
```

One right-to-left pass replaces the original branching recursion.
The same proof works with any number of slots. The measured Scheme
work for this case at length 16 fell from 199,080 to 1,728 units in
the [existing benchmark](../challenges/tiers/SCORES.md).

1. [The exporter](dp/export.ss) runs the existing portfolio and retrieves
   the actual [recursive-summary](../lisp/domains/recursion.ss) proposal.
   It reconstructs the equation table from the original definition and
   checks it agrees with the optimizer's frontend. Four helpers require
   the existing nonempty-argument check and a neutral value on the empty
   suffix. Standalone files use the recursive-summary pass directly.
2. [The certificate generator](dp/proof.py) numbers the source equations
   with the public query at key zero. It rejects cycles among calls
   on the same list. Calls on smaller suffixes may be mutually recursive.
   The source semantics in [Summary.antt](src/Summary.antt) evaluates
   this table independently of the optimizer's slots. Suffix observations
   saturate at the empty list and missing observed heads default to zero.
3. For each proposal, AnTT checks the empty state, one simultaneous
   update for **arbitrary** item and suffix, and agreement of slot zero
   with the query. The theorem `invariant` proves by induction that
   every slot denotes the proposed observation. `backwards` relates the
   right fold to the tail-recursive scan. `verified` gives the result
   on all finite inputs. The expression algebra is a parameter. Each
   generated module proves `dp` for [exact integers](src/SummaryNumbers.antt)
   and `dp64` for the wrapping interpretation. Native input words are
   represented by naturals below 2⁶⁴. These are separate equivalences
   between a source recurrence and its scan within each arithmetic model.
4. [Phases.antt](src/Phases.antt) specializes a bounded number of
   startup steps and verifies a fixed point for the remaining loop.
   [PhaseCost.antt](src/PhaseCost.antt) proves that the number of
   evaluated conditions never increases in the scan semantics.
5. [SummaryWords.antt](src/SummaryWords.antt) checks slot types, indices
   and register capacity and builds guarded startup steps and a single Words loop from the very
   same plan. It decrements the index before loading and stages all new
   values before committing them. The [generated compiler](STAGING.md) accepts all such loops
   by the theorem `SummaryWords.supported`. The [Words theorem](WORDS.md) proves
   preservation from that interpreter MIR to the exact specialized MIR
   handed to the backend. Both AnTT kernels recheck every generated
   certificate in a fresh cache before the candidate binaries are promoted.

**Proof boundary.** The equation frontend, including the Scheme parser,
static modes, guard handling and translation to AnTT syntax, is trusted.
The scan theorem and the MIR specialization theorem share a plan.
A general semantic proof connecting the scan to the generated Words
loop is still open. The C renderer, compiler, linker and runner remain
trusted. The induction does not prove a wall-clock speedup.

## Coverage of the original 220

The exporter tries all 220 tasks and checks the selected family against
the [frozen portfolio](../challenges/tiers/baseline.scm) after discovery.
The original work wins are historical measurements. This experiment
counts proof coverage separately.

| Tier | Certified / tasks | Original work wins among certified | Exact cases | Native answers equal to exact |
| --- | ---: | ---: | ---: | ---: |
| Easy | 20 / 67 | 17 | 1,120 | 1,111 |
| Medium | 31 / 108 | 29 | 1,436 | 1,427 |
| Hard | 4 / 45 | 4 | 241 | 241 |
| Total | 55 / 220 | 50 | 2,797 | 2,779 |

All 2,797 reference results agreed with both Mixie's guest Scheme
summary and the exact Python scan. These include the small cases,
shared input and original size sweeps. The 18 differences with native
arithmetic comprise 17 growth inputs and one shared input across
broken-bridge, three-strides, climbing, decode-digits, tilings-with-holes,
segment-products, suffix-products and odd-selection. For example,
climbing at length 128 gives 407305795904080553832073954 exactly and
8102862946581596898 in a word.

[The independent word oracle](dp/checks.py) memoizes the *source*
equations, wrapping at every operation. Native code matched it on all
6,207 tests, including 3,410 extra cases with extreme values and lengths
up to 256. The tests also check that the entire input array is unchanged.
[The audit](dp/audit.py) rejects mutations to the seed, update, query
observation, source equation, slot index and residual instruction. It
runs short inputs through both source and residual Rattle execution
trees and compares with the binaries. The replay is bounded independently
of the induction proof.

Under `out/dp/<name>/`, inspect `proposal.json` for the normalization,
source, equations, observations, seed, updates and tests, `src/Lib.antt`
for both proof pairs, `residual.mir` for the checked body, and
`compiled.c` and `compiled.s` for the generated code. The other 165 tasks
remain outside this family. Grid recurrences such as edit distance need
a two-dimensional invariant and a proof for reusing a row of memory.
