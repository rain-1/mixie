# Producer7 non-codec repeat

The median paired CPU change was **−0.40%** (−12.5 ms) for fresh setup
plus proved-kernel replay. The duplicate stock controls differed by a
median **1.88%** (60.0 ms) and a maximum **10.03%** (320.0 ms). Three
triplets favored the candidate and three favored the stock mean. The run
does not establish an improvement beyond stock variation.

Producer7 is a separate proof workload with ten induction claims over the
linked Rattle producer. The candidate binds the register addition once in
the private `successors` addition case. This source-level sharing change
differs from generated codec specialization and from persistent proof
checking. The result repeats the [existing Producer7 experiment](../../replication/README.md)
and supplies no positive out-of-family replication for specialization.
Recomputing the same total CPU metric on the original six triplets gives
a −0.31% median change (−10.0 ms) against a median stock gap of 2.88%
(90.0 ms). The [existing body-count probe](../../lookup/README.md) found
seven reads of `successors` in the original proved replay. These reads
give no branch-level reduction counts or CPU attribution.

## Paired total CPU

Each observation sums user and system CPU from setup and proved replay.
Each change uses that triplet’s mean stock CPU as the baseline. The
absolute difference between its two stock controls uses the same
denominator. Medians are taken across the six paired values. Untimed
dual-kernel verification is excluded from the CPU total.

| Triplet | Stock A (ms) | Stock B (ms) | Candidate (ms) | Candidate − stock mean (ms) | Change (%) | Stock gap (ms) | Stock gap (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3200 | 3210 | 3080 | −125.0 | −3.900 | 10 | 0.312 |
| 2 | 3090 | 3140 | 3080 | −35.0 | −1.124 | 50 | 1.605 |
| 3 | 3050 | 3050 | 3060 | +10.0 | +0.328 | 0 | 0.000 |
| 4 | 3270 | 3200 | 3320 | +85.0 | +2.628 | 70 | 2.164 |
| 5 | 3190 | 3110 | 3240 | +90.0 | +2.857 | 80 | 2.540 |
| 6 | 3350 | 3030 | 3030 | −160.0 | −5.016 | 320 | 10.031 |

| Stage | Metric | Stock A median | Stock B median | Candidate median | Median paired change | Largest stock gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Setup | Wall ms | 2925.0 | 2860.0 | 2820.0 | −5.0 | 280.0 |
| Setup | CPU ms | 2905.0 | 2840.0 | 2800.0 | −5.0 | 280.0 |
| Setup | Peak RSS KiB | 119230 | 119390 | 118888 | −393 | 820 |
| Proved | Wall ms | 300.0 | 295.0 | 295.0 | −5.0 | 40.0 |
| Proved | CPU ms | 295.0 | 285.0 | 285.0 | −7.5 | 40.0 |
| Proved | Peak RSS KiB | 28772 | 28574 | 28742 | +73 | 320 |

## Proof checks and replay

The run on kbld.uk used CPU 0, one worker, fresh caches and all six arm
orders from the [frozen protocol](../../replication/PROTOCOL.md).
The source and executable digests matched the original run. All 18
observations passed the ten-claim reports with both stock kernels and
zero axiom dependencies. Within each audit mode the report fingerprints
agreed after scratch-path normalization and removal of the displayed
edited private body. The separate universal equality bridge passed for
both variants in both stock kernels with zero axiom dependencies. The
standalone timing diagnostic again rejected native natural literals in
core text, so there is no per-item timing result.

Use the stock tools and the unchanged [replay commands](../../replication/README.md#replay).
The [raw samples](samples.jsonl) include stage wall time, process CPU,
peak RSS, output hashes and audited report fingerprints.
