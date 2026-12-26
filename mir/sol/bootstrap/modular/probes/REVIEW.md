# Independent RIV-217 acceptance review

Keep ordinary definitions as the default. The confirmation's median direct
CPU was **97.69%** of incremental stock, above the **90%** ceiling. Direct won
all four confirmation rounds against the mean of the stock controls. The
absolute median paired savings were 1.186 seconds over the complete
five-event workload. The independent family supplied no repeatable savings.

The initial run used the implementation before input checks were strengthened.
The confirmation used the reviewed input checks with the same workload and
protocol. Evaluate the shipping code against the confirmation alone. Both
runs covered 80 cells and the reported phases sum to the process CPU charged
in every cell.

| Run | Comparison | CPU ratio | Wall ratio | Peak RSS ratio |
| --- | --- | ---: | ---: | ---: |
| Initial | Fast vs stock | 102.51% | 103.74% | 103.68% |
| Initial | Direct vs stock | 97.74% | 98.33% | 103.07% |
| Initial | Direct vs fast | 95.38% | 94.59% | 99.75% |
| Confirmation | Fast vs stock | 102.53% | 103.09% | 101.98% |
| Confirmation | Direct vs stock | 97.69% | 97.45% | 102.04% |
| Confirmation | Direct vs fast | 95.32% | 93.72% | 99.73% |

Ratios are medians of within-round comparisons. CPU and elapsed totals
sum the five events. RSS is the highest event peak within the round. The
stock gaps below use the mean of the two stock controls within each round.

| Run | CPU gap, median / max | Wall gap, median / max | RSS gap, median / max |
| --- | ---: | ---: | ---: |
| Initial | 0.22% / 0.41% | 0.35% / 0.43% | 0.69% / 2.22% |
| Confirmation | 0.23% / 0.57% | 0.09% / 0.67% | 0.16% / 2.19% |

In the confirmation, preparation plus elaboration cost 66.45 and 66.44
seconds for the two controls across four rounds, 76.35 seconds for fast,
and 65.07 seconds for direct. Direct largely removed fast's preparation
cost while increasing elaboration. The net comparison charges both phases
alongside auditing and the rest of the process.

The Producer7 repeat yielded a 99.60% median candidate-to-stock CPU ratio
(−12.5 ms) and three wins in six triplets. Its duplicate controls had a
1.88% median gap and a 10.03% maximum gap. Producer7 exercises sharing in
a different proof family through a different source transformation.
Even a clear Producer7 speedup would leave generalization of the direct
Take and Offsets rewrite unverified.

Run `python3 modular/probes/independent.py` from the bootstrap directory
to recompute the ratios, paired deltas, wins, control gaps and phase CPU
totals from the retained traces. Three positional paths can override the
initial, confirmation and Producer7 inputs. This calculation uses the raw
records and Python's standard library. The timing review relies on the
recorded workload and did not rerun the kernel proofs.
