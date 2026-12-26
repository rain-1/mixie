# First unseen evaluation

The [protocol](PROTOCOL.md) was committed at `2b9de41` for the compiler at
`93f9655`. An independent author wrote 16 programs after that compiler
freeze. The author checked typing and plain interpretation against handwritten
oracles. The [cases](cases.ss) and [input hashes](SHA256SUMS) were committed at
`13db955` before the first specialization. Another agent tested the timing
harness with synthetic fixtures. Only the combined run using the sealed cases
and the actual residual answers is reported here.

Every case passed at all seven inputs. The interpreter, raw specialization,
ordinary lowering and default demand lowering agreed with the handwritten
oracles. Both stock AnTT kernels checked [112 equations](../results/unseen.antt)
against the original term renderings with no axiom dependencies. A deliberately
wrong answer failed at the expected path endpoint. These public cases now
serve as regression tests. Further tuning needs a new unseen set.

## Results at input 64 on kbld.uk

Each entry is a median of four per-program ratios except the last row,
which uses all 16. Higher is better in the second column, lower in the third.

| Family | Interpreter / raw Mixie | Demand lowering / handwritten | Raw programs free of syntax dispatch |
| --- | ---: | ---: | ---: |
| List traversals | 2.35× | 3.04× | 4/4 |
| Nested recursion | 2.07× | 33.92× | 4/4 |
| Composed folds | 2.32× | 2.91× | 4/4 |
| Small evaluators | 2.26× | 1.57× | 4/4 |
| Overall | **2.26×** | **2.51×** | **16/16** |

Raw Mixie beat interpretation on every program, ranging from 1.73× to 2.62×.
It missed the 5× hypothesis. All 16 raw outputs removed syntactic dispatch,
exceeding the 80% target. The raw programs retain semantic helpers including
closures and recursors. The median raw syntax size was 2.09× the checked
core by the harness's count of pairs and atoms.

After the separate lowering pass the median speedup over interpretation was
10.08×. Seven of the 16 lowered programs cost at most twice their references.
The [oracle notes](NOTES.md) explain where those references do less work.
For example, the pairwise distance oracle uses a closed formula. The lowered
nested traversal still cost about 328× as much. These tests distinguish
removing interpreter overhead from discovering a cheaper algorithm.

The [runner](run.ss) uses the existing calibrated [timing loop](../timing.ss)
on one CPU. It rotates five modes over 12 batches per program, including
checksum accumulation and garbage collection. The [960 samples](../results/unseen.tsv)
exclude construction. A [single first construction](../results/unseen-build.tsv)
per program measured a median of 1.40 ms for Mixie generation plus Chez
evaluation of the raw output, excluding checking and startup. These are small
authored examples. Generalization to large AnTT projects remains open.

## Reproduce

From the repository root with the [pinned tools](../README.md), run

```sh
make mini-unseen
taskset -c 3 make mini-unseen-bench
python3 -B mini-antt/unseen/report.py mini-antt/results
```

Use a CPU allowed on the host. The last command audits the archived samples
and shows per-program medians, median absolute deviations, ranges, syntax
sizes and construction costs. The check verifies the frozen inputs first.
A changed implementation needs its own evaluation against the released cases.
