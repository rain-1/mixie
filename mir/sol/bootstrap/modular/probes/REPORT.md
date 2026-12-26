# Generation cost report

From the bootstrap directory, run the report against all 80 observations.

```sh
python3 -m modular.probes.report /path/to/trace.jsonl
```

The JSON contains comparisons for each event and the entire sequence. Each
round contributes one observation per pair. The stock baseline is the
within-round mean of inc and ii. The sequence sums CPU, elapsed time and
phase CPU, and takes the maximum RSS across events. Time values and deltas
are in seconds, and RSS is in KiB. Wins count strictly lower costs.
Ratios omit rounds with zero baseline cost, and ratio_rounds gives their
denominator count. Absolute gaps are medians of unsigned paired
differences. Preparation and elaboration are also summed within each arm
and round before pairing.

## Observed five-event sequence

Cells show the median within-round ratio, signed median delta, and wins
out of four rounds.

| Pair | CPU | Wall | Peak RSS |
| --- | --- | --- | --- |
| Direct vs. stock | 0.9774, −1.122 s, 4 | 0.9833, −0.854 s, 4 | 1.0307, +12,848 KiB, 0 |
| Fast vs. stock | 1.0251, +1.243 s, 0 | 1.0374, +1.912 s, 0 | 1.0368, +15,509 KiB, 0 |
| Direct vs. fast | 0.9538, −2.343 s, 4 | 0.9459, −2.842 s, 4 | 0.9975, −1,108 KiB, 2 |
| ii vs. inc | 1.0000, −0.001 s, 2 | 1.0011, +0.058 s, 2 | 0.9938, −2,638 KiB, 2 |

The duplicate controls had median absolute gaps of 0.109 s CPU, 0.180 s
wall time, and 2,920 KiB peak RSS. Combined preparation and elaboration
changed by −0.340 s for direct vs. stock, +2.338 s for fast vs. stock,
and −2.668 s for direct vs. fast.

Direct used 97.74% of stock CPU across the full sequence, above the 90%
RIV-217 threshold. This result supports keeping ordinary definitions as
the default.
