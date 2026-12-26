# Scale cost summary

Pass all 64 raw timing rows to `costs.summarize(rows)`. Each row includes
`round` (0 through 3), `mode`, `event` and positive integer `cpu_ns`,
`wall_ns`, `rss_kib` and `audit_ns`. Row order and additional evidence
fields have no effect on the summary. Preserve the raw rows for review.

The JSON-compatible result has three keys.

* `batching` compares the mean of cold joint stock A and AA with cold
  separate stock.
* `specialization` compares staged with the mean of joint stock A and AA for
  each of the five events and for the complete `trace`. Trace CPU, wall and
  audit costs sum over events. Trace RSS takes the maximum of the event peaks
  within each arm before comparing.
* `specialization_gate` records the minimum CPU savings (0.10), observed
  median trace CPU savings and whether the scale experiment clears that
  threshold. Adoption also requires evidence from the separate,
  precommitted family experiment.

Each comparison has one record per metric with `per_round` entries
(`round`, `ratio`, `aa_gap`, `win`), `median_ratio`,
`median_aa_gap` and the count of `wins`. Ratios divide candidate cost by
baseline cost. A win is strictly below 1. The A/A gap is the absolute
difference between joint stock controls divided by their mean.
