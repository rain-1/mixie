# Verified suffix dynamic programming

1. Run the existing portfolio on the original tier corpus. Export the source
   equations independently of discovery, plus the proposed observations, empty
   values and updates. Only accept the unary, integer, total suffix fragment.
   Check the root and all rows, including helper modes and lookahead.
2. In AnTT give the equations a structural semantics independent of the plan.
   Evaluate smaller suffixes recursively and same-length helpers in dependency
   order. Prove by induction that a right fold computes all observations from
   an empty-state equality and a universally quantified one-step equality.
   Check both by conversion for each plan. Instantiate with exact integers
   and with signed comparisons and wrapping 64-bit arithmetic.
3. Generate a backwards Words loop from that same plan inside AnTT. Use
   separate old and new registers for simultaneous updates. Check the exact
   residual MIR and dispatch elimination, and run both AnTT kernels before
   releasing a binary. Distinguish algorithm correctness, lowering and MIR
   specialization in the report.
4. Reuse the tier samples, independent answers, shared input and growth
   streams. Compare native results with a word oracle and separately report
   any disagreement with unbounded arithmetic. Preserve the full denominator
   and show coverage independently from the existing work score.
5. Reject corrupt seeds, updates, observations, source equations and residuals.
   Include empty lists, signed values, simultaneous updates, long inputs and
   overflow. Keep the existing Words compiler working.
