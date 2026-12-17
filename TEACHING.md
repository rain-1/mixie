# Can the compiler teach itself from three failures?

**Four of the other 24 programs got faster.** The teacher received three
plain Scheme programs from the [27 earlier misses](COMPLEXITY.md). It
proposed 18 representations, rejected 15, and saved three successful
ones plus a smaller version of one of them. A separate process loaded
only the compiler, checker and saved rules. It generated five programs.
All five passed correctness and growth checks. One lost on execution cost.

The most important control was to let the same synthesizer start from
scratch on each target, without access to the lessons. **It produced the
same five programs.** The library saved search work. The new synthesis
and verification machinery accounts for the increase in coverage.

[Three teaching programs](teaching/first/train.scm) ·
[All 24 transfer cases](teaching/first/test.scm) ·
[Proposal trace](teaching/first/proposals.scm) ·
[Learned library](teaching/first/library.scm) ·
[Raw results](teaching/first/test-library.scm) ·
[Generated Scheme](teaching/first/test-library-code.scm)

## What transferred

| New task | Lesson responsible | Original work | Generated work | Original / generated |
| --- | --- | ---: | ---: | ---: |
| Trapped rainwater | Equal-sum splits | 47,225 | 10,902 | 4.33× |
| Suffix leaders | Equal-sum splits | 51,290 | 10,215 | 5.02× |
| Distance to next equal value | Second greater | 123,194 | 32,483 | 3.79× |
| Jump above a threshold | Second greater | 112,794 | 28,374 | 3.98× |
| Stock span | Second greater | 4,471 | 23,349 | 0.19× |

The rest declined. The [original scoring protocol](teaching/PROTOCOL.md)
counts a win only when the previous compiler declines, all answers agree,
both growth sweeps meet the existing target, and the generated program
uses less guest work on the existing shared input. None of the three
teaching programs count toward the four. Their own work ratios were 4.16×,
3.67× and 2.88× respectively.

### Equal-sum splits taught a way to carry suffix information

The source walks a list with a running left sum and repeatedly computes
the sum on the right. The teacher determined that one observation per
suffix is enough. The compiler builds those observations once from right
to left, then advances the observation cursor alongside the original input.

For trapped rainwater the new observation is a **maximum**. For suffix
leaders the maximum is only defined on a nonempty list. The checker
specializes the empty, singleton and longer-list cases separately. The
learned representation survives the change of arithmetic. Each new
program supplies its own update.

### Second greater taught two positions, then gave one away

The source searches for the second value above a supplied key. The
teacher tries assigning ordinal positions to the recursive control
states. On a matching head the first observation becomes the head and
the second becomes the old first. On a miss both observations survive.
The checker verifies those equations on both branches. Representing
both states as the first match fails immediately.

The first observation never depends on the second. The teacher exports
that closed part of the program separately. Three other problems reuse
it. Equality gives the distance to the next occurrence. An offset
comparison gives the next jump. Counting skipped elements gives stock
span. The backend implements these queries with the lab's existing
persistent hash or ordered maps and arrays. An earlier position can
also recover the map as it stood after that position.

### Odd-length subarray sums taught a function representation

The helper takes both a Boolean mode and an accumulator z. Remembering
the answer at zero alone leaves a nonzero symbolic residual. The teacher
finds two modes and two evaluation points per mode. For each mode it
reconstructs the entire answer as

```text
F(z) = (1 − z) F(0) + z F(1)
```

The checker substitutes this expression into the recursive definition
and requires polynomial equality for arbitrary z, item and old slots.
A forged quadratic formula agrees at 0 and 1 and fails that check.
This was the most expressive lesson. **No other archive task used it.**

## Did the lessons matter?

The teacher ran again three times, leaving out one example at a time.
Each row below used a fresh Scheme process for the same 24 targets.

| Configuration | Generated plans | Growth passes | Cheaper too |
| --- | ---: | ---: | ---: |
| [Empty library](teaching/first/test-empty.scm) | 0 | 0 | 0 |
| [Without equal-sum splits](teaching/first/test-without-1.scm) | 3 | 3 | 2 |
| [Without second greater](teaching/first/test-without-2.scm) | 2 | 2 | 2 |
| [Without odd-length sums](teaching/first/test-without-3.scm) | 5 | 5 | 4 |
| [All three lessons](teaching/first/test-library.scm) | 5 | 5 | 4 |
| [Synthesize from scratch on each target](teaching/first/test-direct.scm) | 5 | 5 | 4 |

The library attempted 47 rule applications and made zero search
proposals. Direct synthesis tried 80 proposals and then five applications.
Those operations have different costs. A separate [timing run](audit-teaching.ss)
alternated the two paths across ten pairs of batches, each containing
20 complete passes over the 24 programs. Median time per warm pass was
0.769 ms with the library and 1.741 ms from scratch on this machine.
This excludes initial teaching and file loading. Wall time varies.

### Why the stock-span loss counts

With rising prices the original scan stops at its first comparison. The
generated index still has to be built. Changing the order changes the
winner. A follow-up measurement gave these guest work counts.

| 48 prices | Original | Generated |
| --- | ---: | ---: |
| Rising, the official input | 4,471 | 23,349 |
| Equal | 67,874 | 17,962 |
| Falling | 67,874 | 21,062 |

The official loss stands. The sweep target is a finite growth test.
Ordered lookups still have logarithmic worst-case cost, even when the
32, 64 and 128 item runs meet the linear threshold. The implementation
also retains a cursor of suffix summaries and persistent data structures.

## What was automated

I chose the three teaching cases by name and designed a bounded language
of observations for suffix scanners. I wrote the symbolic evaluator,
interpolation and position search, proof rules, storage backends and
code generation. The [teacher](teaching/synthesis.ss) picks roles, modes,
evaluation points, decoder polynomials and assignments of positions to
control states. It derives reusable subprograms from the positions. The
[offline compiler](teaching/compiler.ss) reads those data, binds them to a
new source, and verifies each instantiation. No neural model participates
in teaching, compilation or scoring.

The [archive split](teaching/split.sha256) was fixed before development.
We already knew the archive and its problem descriptions. This measures
transfer on related old failures, with 19 declines included. The verifier
covers the representation laws in its restricted, pure source language.
The source reader, program transformation, indexing implementation and
runtime remain trusted. The checks do not establish arbitrary Scheme
equivalence. The integer fast path falls back to the original on other
input data.

The [scorer](teaching/score.ss) compares against the existing reference
evaluator on the samples, shared input and both size sweeps. The work
meter counts guest transitions and metered collection operations. A
[runtime-only audit](teaching/audit.ss) compared the five saved programs
with their originals on 2,140 additional inputs. Every comparison passed.

## Reproduce the result

Use Python 3, GNU Make, Chez Scheme, patch and GNU sha256sum. The
[replay script](challenges/history/pinned.sh) restores the original
compiler in a temporary directory and checks its recorded hashes. The
offline REPL uses the current compiler.

```sh
make -f teaching/Makefile check-teacher  # three teaching cases only
make -f teaching/Makefile teach          # replay all measurements and compare
make -f teaching/Makefile lessons        # use the library without loading search
```

The replay checks the [frozen sources](teaching/first/frozen.sha256) and
the previous experiment's manifest. It reproduces the proposal trace,
library, decisions, work counts and emitted programs. The separate timing
and price-order measurements run with `chezscheme --script audit-teaching.ss`.
That audit uses the current emitter. Its [first-match optimization](TIERS.md#when-a-position-suffices)
reduces the work for stock span and repeat-distance. The tables above
record the original teaching run.

Try this in the lessons REPL. The first result is the rank-one observation
projected from the second-greater program. The second is a list of distances.

```scheme
(define tasks (read-one "teaching/first/test.scm"))
(define source (list-ref (assq 'repeat-distance tasks) 4))
(define result (compile-learned source))
(pretty-print (car result))
(guest-result (guest-call (cadr result) '(7 2 7 7 2)))  ; (2 3 1 0 0)
```

To run the teacher itself on a collection of trusted definitions, load
`teaching/synthesis.ss` in the REPL and call `(teach definitions)` where
each element is a quoted Scheme program. Use
`(discover-with-lessons source new-library)` to apply its result.
