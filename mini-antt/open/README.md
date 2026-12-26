# Staged open Mini-AnTT terms

Load `mini-antt/open/stage.ss` from the repository root.
`(stage-open '((n Nat) (xs (Vec Nat n))) 'xs)` checks the telescope and
source, then compiles the source once with `compile-core`. Bindings are
ordered from oldest to newest. Each annotation can refer to earlier
bindings, and the source can refer to all of them.

`staged-open-type` and `staged-open-readback` return nameless normal
forms in the neutral environment. Index zero denotes the innermost binder
or, at top level, the last telescope entry.

`(instantiate-open staged '(0 (nil Nat)))` checks the positional
substitution and returns two values, the instantiated normal type and
the normalized result. Each replacement is Mini-AnTT source and can
refer to preceding replacements. The same residual handles every
substitution. Each call checks its result against direct evaluation
and compares the instantiated type against direct inference in the
concrete environment.

The telescope requires distinct names and a complete substitution.
Local binders may shadow context names. Equality follows Mini-AnTT's
existing normalization and conversion rules. This API uses the raw
residual and its semantic environment.

Run the suite from the repository root with
`scheme --script mini-antt/open/test.ss`.
