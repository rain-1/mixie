# Bounded fixed-point search in Mixie

The optimizer needs to know when it can stop generating startup steps
and reuse one loop body. A fact is true, false or unknown. A vector
is stable when **one more simultaneous transfer returns the same
vector**. Seeing a state that appeared two steps ago is insufficient.

Mixie now generates a single executable tree for this search. The
budget is a dynamic input, so the same program works at every budget.
The two DP frontends use the search through
[TransferOptimize](src/TransferOptimize.antt).

## Try it

With the [Rattle toolchain](README.md#reproduce), run from the project root.

```sh
make -C mir search-test
make -C mir recurrence-test
make dp-test
make -C mir verify
```

[The test](mvp/search.py) generates `out/search/src/Lib.antt`. Both
AnTT kernels must check the linked MIR, each successful execution,
the result read from its final block and the optimizer decision.
`out/search/report.txt` summarizes the checked theorem statements.

| Input | Budget | First stable depth | Optimizer decision |
| --- | ---: | --- | --- |
| Constant true guarding a conditional | 0 | 0 | Specialize immediately |
| Empty plan | 0 | 0 | Keep original, no conditional removed |
| Swap two opposite flags | 3 | Exhausted | Keep original |
| Three strides | 1 | Exhausted | Keep original |
| Three strides | 2 | 2 | Emit two startup steps |
| Three strides | 3 | 2 | Emit two startup steps |

The depth is the number of startup steps. A budget of k permits k + 1
comparisons, including depth zero. For
[three-strides](dp/examples/three-strides.rec) the numeric slots stay
unknown and the flags take this path.

```text
depth 0     [?, true,  true,  ?, ?]
depth 1     [?, false, true,  ?, ?]
depth 2     [?, false, false, ?, ?]
next        [?, false, false, ?, ?]
```

The swap alternates forever. [SearchChecks.never](src/SearchChecks.antt)
proves exhaustion for that input at **every** finite budget.

## What executes inside Mixie

[SearchCompile](src/SearchCompile.antt) extends the transfer interpreter
with a root instruction that emits the search controller. The static
parameters are the update count and the initial facts. The root wraps
the same update syntax used for [simultaneous transfer](TRANSFER.md).

```text
language     = SearchCompile.language width seed
compiler     = Stage.generate language
search       = Stage.run compiler (SearchCompile.source plan)
result       = Stage.run search (SearchCode.finish budget)
```

The generated program uses existing tree instructions. A left spine
of pairs represents the budget. The leaf initializes the state, each
pair supplies a tick, and a final labeled node requests the answer.
The three components carried in the left recursive result are the next
vector, current vector and depth.

1. Initialize the candidate at depth zero with the seed and its transfer.
2. On each tick compare candidate and current facts by value. If equal,
   keep the entire previous state. Otherwise advance using the candidate
   as the old vector and save the new depth.
3. At the final node perform the last comparison. Return the first stable
   vector and its depth, or the exhaustion marker.

[SearchEqual](src/SearchEqual.antt) generates the comparison from the
known output width. Each slot distinguishes all three facts. The
comparison also checks for premature termination and extra slots, even
if the extra slot is unknown. The [inlining proof](src/SearchCode.antt)
shows that substituting the current vector into the transfer preserves
its semantics for arbitrary recursive child results.

Once stable, the result stays fixed. The evaluator is eager and still
visits later ticks and evaluates unused selections. This is a guarantee
about the first answer, with no claim of physical early exit, constant
space, or faster compilation. The comparison circuit repeats tail
projections and can grow quadratically with the width.

## Proofs

Write F for `Phases.next p`. [SearchSpec.seek](src/SearchSpec.antt)
defines the independent reference result before the profitability check.
[Search.executes](src/Search.antt) proves agreement for every plan p,
initial vector f and finite budget k.

```text
run (program p f) (finish k) ≡ encode 0 (seek p k f)
```

[SearchGuarantees](src/SearchGuarantees.antt) states the implications
in terms of the existing `Phases.Stable` predicate.

* On success at d, d ≤ k, F applied at depth d preserves that vector,
  and every j < d fails stability. The certificate identifies the exact
  vector reached by d transfers.
* On exhaustion, every j ≤ k fails stability.

[SearchCompile.identical](src/SearchCompile.antt) proves the compiler
generator produces exactly the tree assembled by the optimizer's direct
construction. The direct path reuses the generated transfer and avoids
rebuilding the search compiler during each DP check. Both paths execute
the search as a Mixie tree.

[SearchSelf](src/SearchSelf.antt) also applies the
[self-specialized branch analyzer](SELF_ANALYSIS.md) to the search
interpreter. It proves equality with the same residual program and the
absence of executable static branch nodes. The dynamic selections remain.

[TransferOptimize.decision](src/TransferOptimize.antt) proves that applying
[Mixie's profitability test](REWRITE.md) to the first stable vector
produces exactly `Phases.analyze`. The resulting schedule and compiled MIR syntax
agree with the reference for every budget. The answer and conditional
cost theorems therefore continue to hold for every arithmetic model and
finite input. Cost here measures conditions in the scheduled scan.

## Packed execution and verification boundary

[SearchRun](src/SearchRun.antt) packs the generated program and budget
using the checked tree serializer. Each case then runs one invocation
of the linked MIR evaluator. No host code chooses between iterations.
The certificates include an accepted arena cursor, a single-threaded
Rattle machine path with at most 97 caller entries and a separate abort
path if Rattle denies the first frame. The trace search uses fuel 1024
and depth 96. These are witness limits, independent of the program's
dynamic budget.

[SearchRead.universal](src/SearchRead.antt) covers every accepted
denotation replay from represented code and input in residual mode.
It relates the actual returned value and memory to an exact decoded
answer. A failed read, an exhausted search and a successful depth-zero
answer are distinct. [SearchGuarantees.agrees](src/SearchGuarantees.antt)
connects these reads to the optimizer's decision. Negative tests corrupt
the terminal tag, first depth, exhaustion boundary, vector length and
profitability result.

The general theorem assumes a represented input and an accepted return.
The concrete cases prove such executions exist. The compiler generator
runs in AnTT before the search is packed. Initial machine placement,
general resource bounds and [native lowering](RECURRENCE.md) remain
open. The [packed rewrite demonstration](REWRITE.md) passes this
search result to a generated compiler, uses the resulting rewriter
to decide profitability and recovers the loop from the final bytes.
Schedule assembly remains in AnTT.
