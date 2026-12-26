# Checked vector-head projection

Load `mini-antt/compiler.ss` followed by `mini-antt/demand/pass.ss`. Call
`compile-nat-projected` with a closed surface `Nat -> Nat` term. It returns the
lowered Scheme expression and a list of decisions for the vector heads visited.
`project-vector-heads` returns the checked core term and the same decisions.

For `head` applied directly to a natural-number recursion, the pass requires a
provably positive bound and a step of the form `lam i … (lam a … (push value tail))`.
It computes the last step index and emits an application of an index lambda
whose body is `value`. Removing the accumulator binder checks its references
and adjusts outer indices through nested lambdas, dependent function types, and
their annotations. Discarding the recursion uses the checked language's purity
and totality. The candidate must recheck at the original normalized type.

Bounds handled are successors, positive literals, and addition with a positive
literal operand in either order. The original source must pass the existing
head checker. In particular, a fixed-size vector motive can establish that
head is valid even when the recursion count itself has unknown positivity.
A zero or unknown count keeps the original recursion. The pass also skips
non-direct steps and accumulator-dependent fields. Failed type rechecking
returns the original checked term and `type-recheck-failed`.

Run `scheme --script mini-antt/demand/test.ss` from the repository root.
The tests compare against plain lowering and check for removal of the loop.
