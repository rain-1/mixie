# RIV-265 phase accounting

Run from the bootstrap directory with the two recorded traces from
[the benchmark protocol](../PROTOCOL.md).

```sh
taskset -c 0 python3 modular/probes/shift/compare.py "$ROOT/probe-data1/trace.jsonl"
taskset -c 0 python3 modular/probes/shift/compare.py "$ROOT/probe-data2/trace.jsonl"
```

Each cell is the median of four candidate-minus-baseline CPU differences in
seconds. The stock baseline averages inc and ii within each round. The edits
row sums proof, offsets and common, and the sequence row sums all five events
within each arm and round before pairing. Prep + elab sums its two intervals
before pairing as well. Individual median columns need not add to a combined
median. Negative values favor the candidate.

Prepare includes source preparation, lookup and any required generation. Fast
can populate the elaboration cache during this interval. Both staged arms then
charge their scheduled project checks to Elaborate. The paired difference
estimates how much preparation savings are offset by elaboration costs at
these measured boundaries. Audit includes the two kernel replays. Other is
the process CPU residual recorded by the benchmark. Remaining combines
identity, restore, projects, guard, report and publication. Total includes all
of these costs.

The confirmation run saved 3.357 CPU seconds of cold preparation with direct
versus fast. Elaboration rose by 2.187 seconds, about two-thirds of the
preparation reduction by magnitude. Combined CPU fell 1.160 seconds. Across
the three edited invocations, preparation fell 1.751 seconds and elaboration
rose 0.063 seconds, about 4% of the preparation reduction. The Offsets and
common edits drove the preparation reduction. Restart and the proof edit
reused both generated sources and showed little change in these phases.

Across the entire confirmation sequence, direct saved 5.097 seconds of
preparation versus fast and spent 2.237 more in elaboration. The combined
saving was 2.833 seconds. Audit added 0.268 seconds, measured residual
added 0.015 seconds, and all other charged phases combined added 0.015
seconds. Total CPU fell 2.477 seconds.

Against stock, direct saved 0.345 seconds across preparation and elaboration
and 0.894 seconds in audit, with a total saving of 1.186 seconds. Fast cost
2.436 seconds more in preparation and elaboration and saved 1.238 seconds
in audit, with a total increase of 1.289 seconds. Audit remains part of
the end-to-end comparison and measures verification separately from the
probe work. The initial run showed the same pattern, including a 1.096-second
combined cold saving and a 1.591-second combined edit saving for direct
versus fast.

## Initial run (7339c12)

| Candidate − baseline | Events | Prepare | Elaborate | Prep + elab | Audit | Other | Remaining | Total |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| direct-fast | cold | -3.234 | +2.161 | -1.096 | +0.048 | -0.001 | -0.005 | -1.034 |
| direct-fast | restart | -0.000 | +0.000 | -0.000 | +0.035 | +0.004 | +0.003 | +0.054 |
| direct-fast | proof | -0.000 | +0.000 | -0.000 | +0.013 | -0.003 | +0.001 | +0.015 |
| direct-fast | offsets | -0.666 | +0.022 | -0.651 | +0.042 | -0.004 | -0.002 | -0.630 |
| direct-fast | common | -0.987 | +0.060 | -0.938 | +0.150 | +0.002 | +0.007 | -0.760 |
| direct-fast | edits | -1.649 | +0.063 | -1.591 | +0.233 | -0.006 | +0.005 | -1.367 |
| direct-fast | sequence | -4.909 | +2.223 | -2.668 | +0.293 | -0.004 | +0.008 | -2.343 |
| direct-stock | cold | +0.006 | -0.060 | -0.054 | -0.177 | -0.002 | +0.006 | -0.223 |
| direct-stock | restart | +0.002 | +0.000 | +0.002 | -0.166 | +0.003 | +0.014 | -0.144 |
| direct-stock | proof | +0.002 | +0.003 | +0.005 | -0.193 | +0.000 | +0.003 | -0.179 |
| direct-stock | offsets | +0.005 | -0.152 | -0.147 | -0.156 | -0.001 | +0.008 | -0.302 |
| direct-stock | common | +0.006 | -0.154 | -0.148 | -0.138 | +0.002 | +0.005 | -0.283 |
| direct-stock | edits | +0.012 | -0.306 | -0.294 | -0.489 | +0.001 | +0.016 | -0.760 |
| direct-stock | sequence | +0.021 | -0.361 | -0.340 | -0.824 | -0.000 | +0.042 | -1.122 |
| fast-stock | cold | +3.240 | -2.224 | +1.054 | -0.247 | -0.001 | +0.005 | +0.825 |
| fast-stock | restart | +0.002 | +0.000 | +0.002 | -0.184 | +0.002 | +0.009 | -0.176 |
| fast-stock | proof | +0.002 | +0.003 | +0.005 | -0.203 | +0.002 | +0.005 | -0.195 |
| fast-stock | offsets | +0.670 | -0.174 | +0.505 | -0.195 | +0.002 | +0.010 | +0.318 |
| fast-stock | common | +0.992 | -0.205 | +0.788 | -0.287 | -0.002 | -0.003 | +0.481 |
| fast-stock | edits | +1.661 | -0.362 | +1.294 | -0.702 | +0.005 | +0.013 | +0.607 |
| fast-stock | sequence | +4.930 | -2.584 | +2.338 | -1.098 | +0.002 | +0.028 | +1.243 |

## Confirmation after strengthening input checks

| Candidate − baseline | Events | Prepare | Elaborate | Prep + elab | Audit | Other | Remaining | Total |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| direct-fast | cold | -3.357 | +2.187 | -1.160 | +0.119 | -0.001 | -0.002 | -1.006 |
| direct-fast | restart | -0.000 | +0.000 | -0.000 | +0.034 | +0.007 | +0.004 | +0.050 |
| direct-fast | proof | +0.000 | -0.005 | -0.005 | -0.025 | +0.004 | +0.005 | -0.021 |
| direct-fast | offsets | -0.707 | +0.012 | -0.686 | -0.010 | -0.001 | -0.001 | -0.691 |
| direct-fast | common | -1.042 | +0.054 | -0.984 | +0.173 | +0.001 | +0.010 | -0.814 |
| direct-fast | edits | -1.751 | +0.063 | -1.671 | +0.134 | +0.003 | +0.014 | -1.494 |
| direct-fast | sequence | -5.097 | +2.237 | -2.833 | +0.268 | +0.015 | +0.015 | -2.477 |
| direct-stock | cold | +0.007 | -0.086 | -0.078 | -0.167 | -0.001 | +0.013 | -0.228 |
| direct-stock | restart | +0.002 | +0.000 | +0.002 | -0.188 | +0.008 | +0.013 | -0.169 |
| direct-stock | proof | +0.002 | +0.000 | +0.002 | -0.196 | +0.000 | +0.012 | -0.185 |
| direct-stock | offsets | +0.005 | -0.159 | -0.153 | -0.150 | -0.000 | +0.014 | -0.298 |
| direct-stock | common | +0.007 | -0.148 | -0.141 | -0.180 | +0.001 | +0.012 | -0.306 |
| direct-stock | edits | +0.014 | -0.301 | -0.286 | -0.543 | +0.001 | +0.039 | -0.789 |
| direct-stock | sequence | +0.024 | -0.369 | -0.345 | -0.894 | +0.013 | +0.060 | -1.186 |
| fast-stock | cold | +3.364 | -2.282 | +1.064 | -0.281 | +0.000 | +0.013 | +0.816 |
| fast-stock | restart | +0.002 | +0.000 | +0.002 | -0.198 | -0.001 | +0.006 | -0.192 |
| fast-stock | proof | +0.002 | +0.005 | +0.007 | -0.170 | -0.003 | +0.007 | -0.160 |
| fast-stock | offsets | +0.713 | -0.167 | +0.535 | -0.164 | -0.001 | +0.011 | +0.380 |
| fast-stock | common | +1.049 | -0.202 | +0.834 | -0.367 | -0.003 | +0.000 | +0.507 |
| fast-stock | edits | +1.766 | -0.364 | +1.373 | -0.672 | -0.010 | +0.018 | +0.716 |
| fast-stock | sequence | +5.121 | -2.606 | +2.436 | -1.238 | -0.006 | +0.043 | +1.289 |
