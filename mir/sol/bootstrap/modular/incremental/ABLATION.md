# Follow-up after the six-arm run

The first run gave noisy elapsed times under simultaneous system activity.
Use three reserved worker CPUs on kbld.uk (1, 4, 5) and rotate each mode once
through each CPU. Retain the same timing wrapper, events, pinned objects,
proof checks and three rounds. Keep the original trace intact. This follow-up
isolates the reader and estimates elapsed times with less contention.

* a uses the original scale path.
* reader changes just the audit report parser.
* inc adds identity checks, restore into a fresh private cache, root scheduling
  and publication to the reader path.

Measure reader/a, inc/reader and inc/a as median within-round ratios of the
five-event CPU and elapsed totals. Keep all 45 observations. No staged arm or
claim about the RIV-217 threshold in this follow-up.
