# Paired cost summary

Pass decoded benchmark JSONL rows to `phase_cost.summarize(rows)`. The return
value contains `rounds`, `events` (keyed by event), and `trace`. Each event
and the trace contain `comparisons` and `controls`. Comparisons are
`persistence`, `staged`, `specialization`, `fast_vs_staged`, and
`fast_vs_original`. Controls are `stock` (aa over a) and `incremental`
(ii over inc). The trace's `fast_vs_original` deltas quantify total
overhead relative to the original stock workload.

Each entry gives `metrics` keyed by `cpu_ns`, `wall_ns`, and `rss_kib`,
and `phase_delta_seconds` keyed by phase. Each metric gives `median_ratio`
(candidate over baseline), `median_delta` (candidate minus baseline, in
seconds for time or KiB for RSS), and `wins` (rounds where the candidate
used strictly less). Phase deltas are candidate minus baseline. The
`non_audit` phase is a subtotal of everything outside audit. An omitted
phase other than audit contributes zero. Phases must account for all CPU.

Each trace sums each arm's times before taking control means or pairing.
Trace RSS first takes each arm's maximum across events. The summary rejects
incomplete rounds and duplicate rows. The benchmark protocol calls for three
rounds.

Persistence and specialization have independent comparisons. RIV-217
requires at least 10% net CPU savings over stock and independent replication.
A negative staging result leaves the default path unchanged. The original
archive gap and the instrumented measurements are separate observations.
