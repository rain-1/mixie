# Independent primary-run review

Keep the current default. Specialization increased full-sequence CPU by
3.67% over the ordinary persistent controls. Fast saved 6.97% against stock,
below the RIV-217 threshold of 10%. Ordinary persistence saved 10.61%
against stock in this run and merits independent replication before a
release decision. This review independently recomputes the original
measurements from raw data. The three primary rounds share one host and
one benchmark setup.

## Paired ratios

The script checks all 90 cells, CPU rotation, and exact phase accounting.
For the sequence, it sums CPU and wall time and takes maximum RSS for
each arm before averaging controls. Each reported ratio is the median
of the three round ratios.

| Candidate and baseline | CPU | Wall | Peak RSS |
|---|---:|---:|---:|
| Mean of inc and ii vs mean of a and aa | 0.8939 | 1.1994 | 1.0138 |
| Staged vs mean of a and aa | 1.0457 | 1.0636 | 1.0352 |
| Fast vs mean of inc and ii | 1.0367 | 0.8276 | 1.0254 |
| Fast vs staged | 0.8862 | 0.9333 | 1.0038 |
| Fast vs mean of a and aa | 0.9303 | 0.9714 | 1.0392 |

The median absolute sequence control gaps were 0.379 CPU seconds,
0.838 wall seconds and 364 KiB for a/aa, and 1.180 CPU seconds, 14.664 wall
seconds and 1,348 KiB for inc/ii. An unrelated auxiliary benchmark shared
CPU 3. Treat the wall ratios as descriptive of the observed concurrent
load and exclude them from release credit. Cold begins with empty
application caches and retains the OS page cache. The edits are cumulative
and preserve results, so inference is limited to this ten-project sequence
and its selected edits.

## CPU accounting

The RIV-224 archive at 5f2da72 gives a median paired staged non-audit
delta of +3.872 seconds across four rounds, with a 0.073 second median
absolute stock control gap. This is computed from process CPU minus audit
CPU. The primary rerun gives +3.805 seconds of staged non-audit CPU against
stock. Preparation contributed +6.487 seconds, elaboration −2.595 seconds
and audit −1.360 seconds. In the persistent comparison, specialization
adds +5.232 seconds of preparation while saving 2.748 seconds of
elaboration and 0.650 seconds of audit. Ordinary persistence saves
4.668 seconds in report handling and 3.031 seconds in elaboration while
adding 1.199 seconds for identity, 0.253 seconds for publishing and
0.204 seconds for restore. These are medians of separate paired deltas.
The script checks additivity on individual rows because medians can come
from different rounds.

Run `python3 modular/incremental/independent.py` from bootstrap for
per-event and sequence results. Pass the primary trace path as a positional
argument and the scale trace path via `--archive` to read other copies.
