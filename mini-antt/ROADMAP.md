# Mini-AnTT research plan

The first eight pilots build on [the original self-application experiment](https://linear.app/river000/issue/RIV-158).
The [second round](clients/README.md) found that persistent reuse avoided
recompilation. The full staged route still cost more than stock checking
on the four new proof clients. Keep the stock checker as the default. The [16 previously unseen
programs](unseen/README.md) are now public regression cases. They extend
the 12-program development corpus to 28 distinct benchmark programs.

The next decision is whether a long-lived process can amortize checking
and linking across many repeated requests. Measure that separately from
kernel replay. Retain the same rejection controls and test fresh unseen
families before drawing conclusions about larger projects.

## [Language](https://linear.app/river000/issue/RIV-159)

[RIV-167 · Implement typed List and fold in the Mixie evaluator](https://linear.app/river000/issue/RIV-167)

Typed lists and nondependent right folds pass open readback, bad-type, order and three-projection checks. The AnTT bridge covers the small universe used in these examples.

1. [Add trees, record projections and checked pattern clauses](https://linear.app/river000/issue/RIV-175)
2. [Specify the dependent and cubical boundary with stock witnesses](https://linear.app/river000/issue/RIV-183)

## [Public corpus](https://linear.app/river000/issue/RIV-160)

[RIV-170 · Seed a reproducible public corpus with independent oracles](https://linear.app/river000/issue/RIV-170)

All 12 public programs agree at 107 inputs with handwritten references and both stock kernels. Median interpreter-to-raw CPU ratio at input 64 was 2.20× across programs. The range was 1.66× to 3.07×. These are development results.

1. In progress · [Freeze family splits and expand to 100 source programs](https://linear.app/river000/issue/RIV-176)
2. First frozen set measured · [Publish paired performance and residual quality distributions](https://linear.app/river000/issue/RIV-185)

## [Demand analysis](https://linear.app/river000/issue/RIV-161)

[RIV-169 · Generalize vector head projection with guarded demand analysis](https://linear.app/river000/issue/RIV-169)

The opt-in pass removes validated vector-head loops for positive literals and sums. Zero, uncertain bounds, accumulator dependencies and changes to dependent types retain the original core.

1. [Propagate demands through calls and projections](https://linear.app/river000/issue/RIV-177)
2. [Check demand decisions and cost on unseen consumers](https://linear.app/river000/issue/RIV-186)

## [Fusion](https://linear.app/river000/issue/RIV-162)

[RIV-168 · Fuse a checked map into a consuming fold](https://linear.app/river000/issue/RIV-168)

On the dynamic example, two folds became one and the mapped list disappeared. Both kernels checked the generic fold-map law and its instantiation for the emitted terms. A changed fold seed failed. The pass is still limited to a narrow Nat pattern.

1. [Bound fusion across composed and shared pipelines](https://linear.app/river000/issue/RIV-178)
2. [Check each fusion decision against the fold law and benchmark allocations](https://linear.app/river000/issue/RIV-184)

## [Open terms](https://linear.app/river000/issue/RIV-163)

[RIV-172 · Stage open terms in a checked telescope](https://linear.app/river000/issue/RIV-172)

One compiled term is reusable under checked substitutions. Dependent vectors, neutral recursors, higher-order scope, shadowing and invalid substitutions passed. The pilot still compares each call to direct evaluation.

1. [Reuse neutral computations during conversion](https://linear.app/river000/issue/RIV-179)
2. [Validate open normalization against the stock kernel](https://linear.app/river000/issue/RIV-189)

## [Modules](https://linear.app/river000/issue/RIV-164)

[RIV-173 · Compile separate definitions and invalidate dependents in a DAG](https://linear.app/river000/issue/RIV-173)

A synthetic 100-node chain rebuilt zero definitions on an unchanged run and all 100 after the shared root changed. Diamond and disconnected edits rebuilt exactly the expected entries. The [persistent version](modules/README.md) also handles List Nat → Nat. Editing the decoder invalidated it and both readers, while the length edit invalidated only the length definition.

1. Done · [Persist versioned artifacts with bounded specialization](https://linear.app/river000/issue/RIV-181)
2. Done · [Measure cross-module reuse on a real library](https://linear.app/river000/issue/RIV-187)

## [Verified backend](https://linear.app/river000/issue/RIV-165)

[RIV-171 · Verify a third generated Rattle function with lexical shadowing](https://linear.app/river000/issue/RIV-171)

Rattle verified shadow, indexed and walk for every u64 input. Both kernels audited 15 named declarations with no axiom dependencies. Mutating the shadow constant or walk increment failed at the intended proof goal. The emitter recognizes specific residual shapes.

1. [Generalize emission to a bounded arithmetic and loop grammar](https://linear.app/river000/issue/RIV-180)
2. [Connect a general source-to-residual law to the backend](https://linear.app/river000/issue/RIV-188)

## [Real proof clients](https://linear.app/river000/issue/RIV-166)

[RIV-174 · Cross-check a real byte-reader definition with stock AnTT](https://linear.app/river000/issue/RIV-174)

Both kernels checked an induction proof relating the rendered fold to the original imported InstrTable.Bytes.value-le on all lists of naturals. Nine lowered Scheme observations agreed with the import. The wrong byte answer failed. The [paired client checks](clients/README.md) preserved rejection and measured a 19.4% warm CPU regression. Staging remains opt-in.

1. Done · [Reuse specialized definitions across proof clients with stock fallback](https://linear.app/river000/issue/RIV-182)
2. Done · [Decide whether specialization pays for whole proof checking](https://linear.app/river000/issue/RIV-190)

## Decision criteria

* Count 100 distinct source programs separately from generated variants.
  Report every unsupported input and disagreement. Keep the existing verifier
  holdout separate from Mini-AnTT development.
* On the frozen families, test whether at least 80% lose evaluator dispatch,
  median runtime improves 5× over interpretation, and the optimized code runs
  within 2× of comparable handwritten implementations. Flag reference formulas
  that use a better algorithm.
* For production use, measure complete paired replays across modules and report
  break-even reuse, peak memory, artifact growth and failure preservation.
  A 20% verification CPU saving is a research target. The Scheme timing tables
  cannot establish it.
