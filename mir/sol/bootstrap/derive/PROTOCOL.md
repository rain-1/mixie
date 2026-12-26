# Before measuring the generated variants

RIV-191 and RIV-192 use the instruction table and its enclosing linked
theorem from RIV-157. They share the same decoder. A result on the second
graph is a check on dilution, not independent replication. The earlier
RIV-146 evaluation set remains reserved. Use a separate proof family for
replication and another author for the post-freeze recursion challenge.

## Comparisons

Keep the existing pinned call sites. Compare the original with both
hand-directed modules together (width eight, 32-byte blocks) and with
both independently generated modules together. Use fresh scratch builds.
Check the same public signatures, source bindings, linked image and module
counts, both stock kernels and the all-input laws. Reject any failed check.
Report exact equality of artifacts separately from timing agreement.

Run eight rounds per graph and kernel. Pin one worker per kernel on kbld.uk.
Rotate and reverse the order of the four runs so each occupies every
position twice. Alternate the graph order. Include two independent stock
replays per round. Record raw CPU, wall, maximum RSS and verdict hashes
and verify the object identities before measurement. No profiling binary
or prior verdict is part of timing. Avoid unrelated build work during the
timed series. Do not retry an inconvenient result.

Use each pair's mean stock CPU S and the median fractional saving
(S - candidate) / S over rounds. Noise indicator is median abs(A - A') / S,
not a confidence interval. Report the two kernels separately. Evaluate
recovery only when reference saving exceeds that indicator. Require
generated saving above noise and at least 80% of reference saving.
A new family and all correctness checks must pass before claiming success
on the bounded automation goal.

## Cost and decision

Include generation, compilation and isolated dual-kernel audit, even
when measuring a single kernel. Record first client preparation separately
from replay. Screen at 1, 10 and 100 replays plus one rebuild at the
midpoint of 100. Treat 100 unchanged replays as optimistic until measured
development traces justify it. Require at least 10% net CPU saved on a
substantial workload after setup and an independent benefit outside the
codec, both exceeding noise. No production change on missing evidence.
Keep decisions about the generator, the speed of checked output and the
economics of the whole build separate.
