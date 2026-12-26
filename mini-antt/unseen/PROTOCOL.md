# First unseen Mini-AnTT evaluation

Freeze the subject at Mixie commit `93f9655bcce5b1051fef4d1e81674f36a9f11aa7`
before writing any evaluation cases. Use its checker, interpreter, specializer,
compiler, standard lowering and default demand lowering unchanged. Leave the
separate verifier evaluation and its reserved inputs alone.

An independent author supplies 16 new closed Nat → Nat programs with
handwritten Scheme oracles. Four programs each use list traversals, nested
recursion, composition of folds and tiny expression evaluators. Compare with
the public corpus and reject duplicate terms. Counts do not include mechanical
parameter variations. The author may check types and references independently
but should not run specialization, measure performance or select cases on
that basis. Freeze the complete case file by SHA-256 and commit it before
the first specialization. Keep all failures in the report. Record any errata
separately. Once published this set becomes a regression suite.

For every case compare the oracle with interpretation, raw Mixie, ordinary
lowering and default demand lowering at 0, 1, 2, 5, 13, 32 and 64. Cross-check
the emitted equations with both stock AnTT kernels. At input 64 on one pinned
CPU of kbld.uk use the existing calibration, warmups and 12 rotated batches.
Report per-case medians, dispersion, family summaries, cold construction
cost and residual sizes. Time the handwritten reference separately and
identify cheaper algorithms. Count removal of syntactic evaluator dispatch
separately from remaining semantic helpers. The primary metric is the
median of per-program interpreter/raw median CPU ratios. Keep the 5× raw,
within 2× of handwritten and 80% dispatch-removal thresholds as hypotheses.

These programs are unseen by the frozen compiler's developers at the time
of the freeze. They are an authored sample, with no claim of random sampling
or representativeness of large proof workloads.
