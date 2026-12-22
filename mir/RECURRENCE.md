# Verified specialization of recursive list programs

Write the recurrence. Rattle infers which suffix values to remember, checks
the dynamic program against the equations, then uses abstract interpretation
to remove repeated tests. Mixie's generated Words compiler specializes the
resulting loop. A new source file can take this path without Scheme.

## Try it

Use the [Rattle toolchain](README.md#reproduce) with Python 3.10+ and GCC
on x86-64 Linux. From the repository root, run

```sh
make -C mir tools
make -C mir recurrence
out/recurrence/stock-cooldown/compiled 1 2 3 0 2
make -C mir recurrence SOURCE=dp/examples/decode-digits.rec
out/recurrence/decode-digits/compiled 2 2 6
```

Both answers are 3. The first is the best profit with a cooldown after
a sale. The second counts ways to read 226 as letters numbered 1 to 26.
Use an absolute path for a file outside `mir/`. Only run the executable
after a successful build. A failed rebuild can leave the last one in place.

Here is [the trading example](dp/examples/stock-cooldown.rec).

```python
def free(i):
    if end(i):
        return 0
    return max(free(i + 1), holding(i + 1) - xs[i])

def holding(i):
    if end(i):
        return 0
    after = 0 if end(i + 1) else free(i + 2)
    return max(holding(i + 1), xs[i] + after)
```

The first function is the query at index zero. Staying free and buying
today are the two choices in the first equation. The second equation
compares holding with selling. Selling skips the next day. As in the
benchmark, both terminal balances are zero. With negative prices this
convention can reward buying on the last day.

### Source rules

[The reader](dp/recurrence.py) parses a Python-shaped expression language
with `ast.parse`. It never executes source as Python.

* Each function takes `i`, starts with `if end(i): return <integer>`,
  optionally binds local expressions once each and returns an integer.
  Bindings are expanded as expressions. They do not imply shared execution.
* Use `xs[i]`, `xs[i + k]`, `end(i + k)` and calls `f(i + k)`.
  Offsets are literals from 0 to 255. Calls must advance by at least one.
  Mutual recursion is allowed. At or beyond the end, `end` is true,
  a read is zero and a call returns that function's base value.
* Use signed literals, addition, subtraction, multiplication, two-argument
  `min` and `max`, comparisons `<`, `>`, `==` and conditional expressions.
  Tests must be Boolean. Branches must have the same type.
* The command line takes up to 256 signed 64-bit items. Arithmetic wraps
  at each operation. Signed comparisons happen after wrapping. The state
  and expression scratch space must fit the Words register budget.
  Use `python3 -B mir/dp/checks.py out/recurrence/stock-cooldown 1 2 3 0 2`
  to run the inferred scan with exact integers.

## How Rattle finds state

[Recurrence.discover](src/Recurrence.antt) computes a set of demands.
A read d positions ahead on a newly extended suffix needs the old suffix
at position d−1. Maintaining that slot requires every lag down to zero.
The collector deduplicates these demands, pins the query at slot zero
and builds updates from the same recurrence syntax. It never uses samples
or a benchmark name. For the trading program it finds four slots.

| Value on the old suffix | Initial value | Value after prepending price x |
| --- | --- | --- |
| Free balance F | 0 | max(F, H − x) |
| Holding balance H | 0 | max(H, x + (if E then 0 else D)) |
| Is the suffix empty E | true | false |
| Free balance one day later D | 0 | F |

All right sides use the old state. The inferred plan is a proposal.
Each build checks `discovered` and `basis-ok` against Rattle's own
computation, then proves the seed, simultaneous step and query with
[Summary.Invariant](src/Summary.antt). This is translation validation
for each accepted recurrence. The discovery procedure need not find
a plan for every conceivable equation.

## A verified abstract interpreter

[Phases](src/Phases.antt) adds two constructs to the language of scans.
`once` consumes one item if present. `steady` repeats an update over the
rest. An empty input immediately returns the current state at either
construct. The scan visits items from right to left.

Each slot gets one fact from **true, false, unknown**. Numbers are unknown.
A known slot becomes a Boolean literal. A conditional with a literal
test reduces to the selected arm. The transfer function reads the
simplified updates simultaneously and keeps only known Boolean results.
A comparison depending on the next item stays unknown. No sample values
enter this computation.

[Mixie specializes its own branch analyzer](SELF_ANALYSIS.md) to
implement the three choices. `Phases.choice` checks the result against
the direct rule. `AnalysisPolicy.schedules` proves that using the
decisions read from the packed MIR runs gives identical schedules
for every plan and budget.

[Simultaneous abstract transfer](TRANSFER.md) goes one step further.
The compiler now uses `TransferOptimize.optimize`, which runs the
generated Mixie program to advance all slots from one old vector.
`TransferOptimize.schedules` proves equality with the reference schedule
for all plans and budgets. [The bounded search](SEARCH.md) now
runs inside Mixie as well. [Mixie rewrites expressions](REWRITE.md)
under the first stable vector and checks for a strict reduction in muxes.
Each startup step uses its own vector with the same rewriter.

In the trading example E starts true, so the first update uses zero.
Thereafter E stays false and every remaining update uses D. In
[three-strides](dp/examples/three-strides.rec) two flags follow the path
`(true,true) → (false,true) → (false,false) → (false,false)`.
The first two iterations return 1 and 2. Subsequent iterations need only
the sum of the three remembered values. Even the residual loop has no
test for either special case.

The current policy allows up to three startup steps. The algorithm checks
for an exact fixed point and requires fewer conditional expressions in
the repeating body. If either check fails it keeps the original scan.
The budget controls code growth. The theorem quantifies over every budget.

| Theorem | Guarantee |
| --- | --- |
| `Phases.sound` | Rewriting under valid facts preserves expression evaluation. |
| `Phases.analyzed` | Every selected repeating body starts with an inductive fact vector. |
| `Phases.preserve` | The scheduled scan preserves the full final vector, including for short inputs. |
| `Phases.optimized` | For every arithmetic model, plan, budget and finite list, the optimized answer equals the original answer. |
| `PhaseCost.no-more` | For every such input the optimized schedule evaluates at most as many conditions. |

[The cost proof](src/PhaseCost.antt) counts a test for a length guard,
a conditional expression and each comparison, minimum or maximum. Only
the taken arm contributes its work. The proof uses expression equality
to show both versions choose the same arm, then state equality to compare
the remaining iterations. Both versions pay the final failed length test.
On three items the checked three-strides example goes from nine tests to
four. The model excludes arithmetic cost, register traffic, generated code
size and processor timing.

[SummaryWords](src/SummaryWords.antt) emits a guarded prefix and one
loop. It returns slot zero on early exhaustion. Every plan uses two
register banks for simultaneous assignment. `supported-schedule` proves
opcode support and `staged-correct` applies the Words machine-preservation
theorem to the generated module. Each build checks register layout, the
exact residual MIR and the absence of dispatch.

**Remaining proof boundary.** The source reader is trusted. The equation
proof ends at the scheduled scan. The MIR proof starts at the Words
interpreter MIR for that schedule. A general proof that this lowering
implements scan semantics, including the cost correspondence, is open.
The C renderer, GCC and process startup remain outside the certificate.

## Reproduce the benchmark

```sh
make -C mir transfer-test
make -C mir search-test
make -C mir recurrence-test
make dp-test
make -C mir verify
```

The first command uses Chez Scheme to obtain reference cases for the
five [direct examples](dp/examples). It adds 121 small lists per example
and 62 extreme or long word inputs. The examples overlap the existing 55.
They do not increase the count of distinct certified tasks.

The second command reruns the original 220-task selection. The existing
Scheme proposals for its 55 supported tasks now pass through the same
verified Rattle optimizer. This isolates the effect of specialization
from changes in state discovery. The remaining 165 receive no new claims.

| Measurement | Original | Specialized |
| --- | ---: | ---: |
| Conditional expressions in the repeating updates of the 25 changed programs | 65 | 20 |
| Executed conditions across their 1,343 tier cases | 86,082 | 58,415 |
| Rendered C bytes across those programs | 53,161 | 68,394 |

Sixteen repeating updates lost all conditional expressions. Comparisons
inside min and max and the loop guard can remain. The instrumented runs
showed 1,250 cases with fewer conditions and 93 ties. That is a 32.1%
reduction in total conditions over the changed programs. Their rendered
C grew by 28.7%. These measurements say nothing about wall-clock speed.

[Instrumentation](dp/measure.py) counts guard evaluations in separate C
builds of the original and scheduled loops. It compares their answers
on each case. The released binary has no instrumentation. Across all
55 programs the exact reference scan matched 2,797 tier answers. The
native runs matched 6,207 wrapping-word answers. The same 18 differences
from unbounded arithmetic are detailed in [DP.md](DP.md).

Inspect `out/dp/phases.md` for the ranking, `out/dp/report.json` or each program's `phases.json`.
The original equations, inferred slots and tests are in `proposal.json`.
Read `src/Lib.antt` for `accelerated`, `accelerated64`, `no-extra-tests`
and `correct` under `out/recurrence/<name>/` or `out/dp/<name>/`.
