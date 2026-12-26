# Cold check of the same pair

For RIV-223 run three rounds, rotating (A, AA, joint) one place left
each time. One CPU (1) on kbld.uk. Start each arm as a fresh Python process
in a new directory. Include startup, production Rattle compilation of the
four units and their interfaces, construction of both AnTT projects,
elaboration of Producer7 followed by the codec, checking object and public
statement identities and auditing all 14 proofs with both kernels.
Time with process-tree CPU and elapsed time. Record GNU time's maximum RSS
for each invocation, which is not an aggregate over simultaneous processes.
Do not include offline report generation or removal of retained evidence.

A and AA each have two private caches and two full dual-kernel audits.
Joint has one private cache across the two elaborations and one full
dual-kernel audit. Both use the same pinned source and obligations. Require
the same input objects as in RIV-222. No cross-run cache or inherited proof
decisions. Use median within-round ratios against the two-control mean,
report the median relative absolute control gap and keep all rounds.
An invalid proof or changed input aborts the experiment. No switching
defaults or counting this comparison towards the specialization gate.
