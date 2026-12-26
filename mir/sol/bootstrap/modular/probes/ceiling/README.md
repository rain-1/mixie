# RIV-258 · Preparation ceiling

Run `taskset -c 0 python3 modular/probes/ceiling/measure.py` from the
bootstrap directory. This calculation reads the [RIV-233 trace](../../incremental/results/trace.jsonl) without rerunning the benchmark.
It uses the original phase-accounting and complete-round checks. Sum the
five events for each arm, average the two controls within each round, then
take the median of the three paired ratios.

| Comparison | Candidate CPU / baseline CPU |
| --- | ---: |
| inc/ii vs a/aa | 89.3916% |
| staged vs a/aa | 104.5716% |
| fast vs inc/ii | 103.6688% |
| fast vs staged | 88.6199% |
| fast vs a/aa | 93.0302% |
| fast with zero preparation vs inc/ii | 93.6924% |

In the counterfactual, subtract every nanosecond recorded as `prepare`
from fast and keep the measured inc/ii controls and all other fast phases
fixed. This gives specialization 6.3076% savings against persistent
stock. To reach 10% against that baseline, another 3.6924 percentage
points of baseline CPU must come out of the remaining fast work. The
shortfall is 1.920 CPU seconds in the median round and 1.106–2.583 CPU
seconds across the three rounds. The stock comparison includes the
benefit of persistence and answers a different question.

This ceiling applies to deleting the measured preparation bucket in
isolation. Preparation generates and fingerprints inputs used by the
frontend. A different generation or caching strategy can change which
inputs are presented for elaboration, which cached work remains reusable,
and which events pay for that work. Moving work out of preparation may
shift it into restore or elaboration, while frontend improvements can
reduce those phases too. Measure the complete sequence again to estimate
the combined effect.
