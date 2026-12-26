# Development trace costs

Run `python3 report.py PATH-TO-trace.jsonl` from this directory. The report
requires one row for each of the five events in each of the four arms and
four rounds. A partial trace produces an error.

Per-event and whole-trace results use process CPU time and elapsed time
in nanoseconds and peak RSS in KiB. Whole-trace figures sum CPU and elapsed
time within each arm and take its highest step RSS. Elapsed time is measured
under the trace's concurrent schedule. It does not estimate latency for a
sequential stand-alone build.

For every event and metric, compare each generated arm against the mean of
the two stock arms in the same round. Negative fractions indicate a
reduction. Stock noise is the absolute gap between the stock arms divided
by their mean. Shared versus isolated uses the isolated arm as denominator.
Medians summarize four paired round fractions.

The replay-only CPU model charges the measured full cold step for the first
check. Each subsequent replay uses the cold row's sum of both kernels'
`cpu_ns` across table and codec checks. Kernel CPU includes `--show` and
excludes Python postprocessing. The 100-check midpoint scenario replaces
one replay with another full cold check. It applies the same schedule
to stock and generated arms. The horizons are sensitivity estimates
rather than measured edit rates. Per-round break-even is the first
strictly cheaper check count under the single-cold model. A JSON null
means the generated arm never becomes strictly cheaper in that round.
