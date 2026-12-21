# Experiment reports

Start with the [benchmark overview](tiers/REPORT.md) for the largest
reductions, progress across seven runs, wins by optimization and every
generated program that missed a win. Each problem links to its source.

| Question | Evidence | Reproduce |
| --- | --- | --- |
| Which of the 220 programs got cheaper? | [All scores](../challenges/tiers/SCORES.md) and [raw work counts](../challenges/tiers/baseline.scm) | `make tiers-test` |
| Can the search optimize itself? | [All 14 attempts, controls and selector costs](refinement/REPORT.md), [method](../REFINEMENT.md), [compiled search](refinement/self.scm) and [programs](refinement/verified.scm) | `make refinement-test` |
| What does a cache address already tell us? | [Omitting redundant checks, six cost comparisons and a collision counterexample](refinement/ADDRESS.md) | `scheme --script refinement/test-address.ss` |
| When can the compiler forget a value? | [Isolated results, controls and all seven changes](lifetime/REPORT.md), [method](../LIFETIMES.md) and [guest code](lifetime/plans.scm) | `make lifetime-test` |
| Can a moving maximum lead to a monotone deque? | [Scaling, controls and all four new wins](windows/REPORT.md), [method](../WINDOWS.md) and [emitted code](windows/plans.scm) | `make windows-test` |
| Can the compiler derive a monotone stack? | [Search results, controls and stress tests](dominance/REPORT.md) and [emitted code](dominance/plans.scm) | `make dominance-test` |
| How did the compiler gain 26 wins in one round? | [All 27 new plans, including a growth miss](../DERIVED.md) | `make derived-test` |
| Why did a linear scan get 234× slower? | [Demand analysis and the corrected schedule](../TIERS.md#when-the-table-hurts) | `make demand-test` |
| What were the original and optimized complexity bounds? | [Original 160-program study](../COMPLEXITY.md) | `make report` |
| Do abstractions transfer to unseen programs? | [Frozen 20/80 experiment](../TRANSFER.md) and [scorecard](../challenges/transfer/first/SCORES.md) | `make transfer` |
| Can the system teach itself reusable analyses? | [Training and controls](../TEACHING.md) | `make -f teaching/Makefile teach` |
| Can it improve its own abstract interpreter? | [Self-optimization experiment](../META.md) | `make meta` |
| Can it remove layers of interpretation? | [Working paper](../PAPER.md) and [transcript](../paper/self-optimize.txt) | `make self-optimize` |

Run `make reports` to generate the current benchmark and the four isolated
experiments in `out/tiers/`, `out/dominance/`, `out/windows/`,
`out/lifetime/` and `out/refinement/`. The historical studies
keep their own snapshots. The [experiment guide](../GUIDE.md) lists
the remaining demonstrations.
