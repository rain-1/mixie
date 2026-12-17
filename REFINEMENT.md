# A dynamic program that chooses the keys of dynamic programs

[All 14 attempts and controls](reports/refinement/REPORT.md) · [The compiled selector](reports/refinement/self.scm) · [All 220 scores](challenges/tiers/SCORES.md)

Suppose a recursive call has five arguments. If two calls agree on
just two of them, can they share an answer? The safest first guess is
to keep all five. The cheapest address to compute uses none. We tried
starting with the empty address and making the program itself show us
where that choice breaks down.

The [previous compiler](challenges/tiers/before-refinement.scm) declined
14 programs. The new search generated six plans. Three won, all on Hard
problems. **The same search also turned its own recursive decision
procedure into a dynamic program.** These results answer different
questions. The small searches on the benchmark were cheaper to run
with the original procedure. On a synthetic 15-feature search, the
self-compiled procedure finished under a budget that stopped the original.

## Watch a key emerge

Consider the naive [burst-chain program](challenges/tiers/hard.scm#L11).
Its main helper has five arguments. They describe a suffix, an interval
length, two boundary values and a position to try. The search uses
numbered positions. It has no vocabulary for intervals or neighbors.

The [trace for this program](reports/refinement/verified.scm#L323)
identified two sites that revisit the same calls. Both pass a literal
zero as the fifth argument. The compiler can omit that argument from
both the address and the equality test at those sites. The search then
makes two mistakes.

| Proposed address | Calls on the same input | Answers | Required distinction |
| --- | --- | --- | --- |
| Empty | `(0 2 1 1 0)` and `(0 1 1 1 0)` | 2 and 1 | Position 1 |
| Position 1 | `(0 1 1 1 0)` and `(2 1 1 1 0)` | 0 and 2 | Position 0 |

The two rows come from different probes. Within each row the first
coordinate is the offset into one immutable input. The search settles
on **positions 0 and 1**. Each counterexample forces a different field,
so no smaller projection could separate these observations.

The emitted program uses that address to look up a record. It still
checks all four varying live fields before reusing the answer. A wrong
guess about the boundaries can cost a recomputation. It cannot, on its
own, cause an incorrect cache hit.

| Implementation at six items | Guest work |
| --- | ---: |
| Original recursion | 123,421 |
| Cache every call using every argument | 125,231 |
| Discovered sites and fixed fields, address by all varying live fields | 96,627 |
| Same sites and checks, address by the two selected fields | **92,485** |

This comparison locates the saving. Most of it comes from choosing
where to cache and omitting fixed fields. Refining the address saves
another 4,142 units. For the other five generated programs the chosen
address costs exactly as much as using every varying live field. Caching
everything already helps two of them. [See all five controls](reports/refinement/REPORT.md#what-did-the-search-contribute).

## How a counterexample changes the program

1. [Lower pure Scheme](lisp/derived/refine/source.ss) to first-order
   equations over one immutable numeric list. A suffix becomes an offset.
   Unification keeps cursors distinct from computed numbers. A least
   fixed point propagates argument dependencies through tests, results,
   bindings and calls. For instance, a history passed only to the next
   history can disappear from the cache even when it changes at every step.
2. [Run the same probes](lisp/derived/refine/trace.ss) for every source.
   Inside each run, record the call graph keyed by procedure and live
   operands. Compute the size of the corresponding unfolded call tree
   as repeated nodes are visited. Require at least one tree with twice
   as many calls as graph nodes. Collect the static call sites that
   reach nodes with multiple incoming calls. No code from the scoring
   harness supplies inputs or answers.
3. [Propose an address](lisp/derived/refine/search.ss) for each such
   procedure, initially empty. Look for calls within a run with the
   same projected arguments and different answers. When the answers
   agree, also look for distinct live states that could evict one another.
   Each conflict yields a set of positions where the two calls differ.
   Every new address must contain at least one position from that set.
4. [Solve the minimum hitting-set problem](lisp/derived/refine/choose.scm)
   in guest Scheme. One bit per conflict tracks the obligations still
   unsatisfied. Including feature `j` costs `2^m + 2^j`, where `m` is
   the number of available features. The high part minimizes the number
   of fields. The low part breaks ties by feature mask. Repeat until the
   finite traces have no remaining conflict or the budget runs out.
5. [Emit ordinary guest Scheme](lisp/derived/refine/emit.ss). The
   generated procedure threads an immutable hash table through the
   computation. Its address combines the procedure number with the
   selected fields using a radix of 1,000,003. Unequal tuples can
   produce the same address. A tag and full live-operand check protect
   every lookup. On a mismatch the program computes the answer and
   replaces the record. Each invocation starts with an empty table.

The supplied ingredients are suffix indexing, memoization, a search
space of argument projections, the conflict tests and a cost objective.
The compiler discovers the sites, the projections and the evidence for
those choices. The isolated search never loads an interval solver or
the saved lessons. The [manifest](refinement/frozen.sha256) pins the
new search files, exporter and earlier scores. These were visible
development problems. A fresh blind evaluation is still needed to
estimate transfer.

## The search as its own input

The selector considers both skipping and taking the next feature.
Here is the body of its [actual Scheme source](lisp/derived/refine/choose.scm).

```scheme
(define (choose xs missing)
  (if (= missing 0) 0
      (if (null? xs) 1152921504606846976
          (min (choose (cddr xs) missing)
               (+ (car xs) (choose (cddr xs) (bits-and missing (cadr xs))))))))
```

The large literal is an impossible cost above every legal solution.
Different sequences of decisions can leave the same suffix of choices
and the same outstanding obligations. In the [bootstrap trace](reports/refinement/self.scm#L14)
the first conflict requires the obligations. The next one requires the
suffix position. Those two coordinates identify a subproblem. With
`m` features and `c` clauses, there are at most `(m + 1) × 2^c` such
pairs. When there are few clauses, the number of distinct pairs can be
far smaller than the `2^m` subsets. The bound concerns distinct states.
Eviction can reintroduce work, and the number of clauses can itself grow.

The [experiment](refinement/self.ss) installs the generated procedure
as the selector and compiles the same source again. The code, witnesses
and query sequence match. It also forces each version on all 14 sources
and checks every decision. The host still performs lowering, tracing,
counterexample extraction and emission. Self-application here covers
the recursive combinatorial search inside that pipeline.

The [wide synthetic case](refinement/examples.ss) advances many scores
in lockstep. A 15-feature discovery needs three selector calls. The
original took 2,252,224 guest units. The compiled version used 70,764
plus 917 to bootstrap. With a hard limit of 100,000 the original stopped
mid-search and the generated one finished. The **31.42×** ratio measures
only guest selection work including that bootstrap. The host-side work
has no charge in this comparison. The [full curve](reports/refinement/REPORT.md#the-engine-as-its-own-input)
shows losses at smaller sizes, including eight and nine features where
the current heuristic already switches to generated code.

## What is safe to forget?

The search proves a minimum for the observed conflicts within its feature
language. Probe agreement alone cannot justify discarding a live operand.
In the [hidden-input control](refinement/examples.ss), two counters
advance together until the input contains 99. No probe contains 99.
On `(0 0 0 99)` a version checking only the chosen fields returns 79.
The guarded program, original source and separate evaluator return 72.

The correctness argument assumes a terminating, well-defined pure
execution on a finite list of exact numbers. The only list values in
the equations are suffixes of the same input. Offsets therefore preserve
the supported list observations. Agreement on the dependency closure
preserves every test and result needed by a call, by induction on its
evaluation. The guard checks that agreement, allowing static omissions
only for dead operands and common literals at the selected sites.
Mutating a stored plan triggers reanalysis and rejection if the result
differs. This check is a reproducibility check of the compiler's own
derivation. A [second checker](refinement/audit.ss) uses the probe rows to
replay 31 conflicts and exhaustively enumerate the alternatives at 45
decision points for the six programs and the selector. It checks each
proposed minimum and looks for unresolved conflicts in the final keys.
The independent evaluator and differential tests check returned values.

The search bounds each of 35 probes to 30,000 expression visits, skips
unsupported or over-budget probes, and limits the grammar to ten
procedures, twenty arguments per procedure and 128 counterexamples
per key. A plan can increase work even when every reuse is correct.
In particular, `prefix-repairs` retains many distinct balances, misses
the growth target and costs more on the shared input. The next experiment
should ask whether a counterexample to **profitability** can rule out a
cache placement before a full benchmark run.

## Reproduce the experiment

```sh
make refinement-test
make tiers CHALLENGE=burst-chain
make tiers-test
```

The [exporter](refinement/export.ss) selects previous declines in corpus
order. A [fresh process](refinement/isolated.ss) receives source expressions
with their original identifiers, without problem records, scores or
oracles. The [checker](refinement/check.ss) rejoins the decisions with
their tasks, normalizes fresh temporary names, replays both selectors
and runs the controls. The final command reruns all 220 programs,
including the two growth streams for each new plan. It checks the 214 unchanged
rows against the [refinement snapshot](challenges/tiers/before-event-history.scm)
and separately checks the two [event cost changes](TIERS.md#when-a-position-suffices). To inspect the bootstrap
interactively, start Chez Scheme in the repository root and run

```scheme
(load "experiments.ss")
(define p (discover-refinement rf-kernel))
(pretty-print (plan-report p))
(define selector (plan-program p))
(define q (rf-columns '(0 1 2) '((0 1) (1 2))))
(list (rf-execute rf-raw q) (rf-execute selector q))
```

Both answers are 10. The high part is the cost of one field, 8, and
the low mask 2 selects position 1, which satisfies both clauses.
