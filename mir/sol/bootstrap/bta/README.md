# Binding-time analysis in Rattle

Run `python3 -B mir/sol/bootstrap/bta/check.py` from the repository root.
The runner compiles `analysis.rt` and the generated harness with the production
Rattle compiler, executes their MIR, and checks concrete outcomes with the B1
reference evaluator. Artifacts are written under `out/bta2`.

## Calling from an emitter

`analysis::bta_analyze(image, kinds, values, facts, scratch, fuel)` accepts a
structurally validated B1 image and dense binding vectors in static slot order.
Kind 0 is unbound, 1 is a bound word, and 2 is a bound program. The caller
supplies B1-typed bindings. Each instruction's incoming row occupies
`1 + 2 * register_count` words in `facts`. The first word is 0 for
unreachable or 1 for reachable. Each register then has a tag and value
pair. Tag 0 denotes an arbitrary word and tag 1 denotes the constant in the
value word. `scratch` requires two words per instruction.

The result gives the B1 status and remaining fuel. Status 1 reports a binding
vector length mismatch and status 3 reports insufficient scratch or fact
capacity. Status 6 reports exhausted analysis fuel. Facts may be partially
written on failure and may be used only after status 0. Larger caller slices
are permitted. The function owns no allocation.

`bta_contexts` additionally accepts concatenated images, descriptor triples
`[image start, image end, binding start]` with the first triple as the root,
and concatenated binding vectors. Offsets and all image and binding data must
be validated by the caller before entry. Kind 2 denotes the start offset of a
bound program in the same image slice. Descriptors may reuse the same image
with different static vectors. Each call looks for a context whose image,
word-input arity and static arguments match. An unlisted or unbound call has
an arbitrary return value. Runtime arguments remain abstract at all context
entries. The routine uses four scratch words per instruction of the largest
context, the full root fact matrix, a reusable fact matrix large enough for
the largest non-root context, and two summary words per context. A summary
tag of 0 denotes no successful return, 1 a constant successful return, and
2 an arbitrary successful return. The bound program's static signature and
the forwarded values must be type-correct for a concrete invocation to succeed
under B1.

## Fixed points and effect boundaries

Per-instruction pending flags retain work after a first visit, loss of a
constant at a join, or discovery of a back edge. A reachable register fact
remains constant only if all incoming abstract values agree. Each reachable
row moves from a first predecessor fact to progressively less precise
facts. Calls with a matching context use a summary only for their successful
continuation. Context sweeps start with no successful return facts and widen
until stable. Finite reachability and return derivations give the induction
for recursive calls. Fuel covers row initialization, queue probes, transfer
rows, call matching, and summary scans.

B1 loads always remain dynamic. B1 emits append to a disjoint mutable output
span and cannot mutate the borrowed input span. The test rejects an aliased
span through B1 and checks that loads remain dynamic around an emit. Bounds,
capacity, overflow, call effects, and explicit refusal must retain their B1
behavior in residual code. A known overflowing add has no successful
successor. A constant return summary does not authorize removal of its call.
The tests also cover recursion with forwarded bound and unbound modes, a
diamond with conflicting constants, and a loop with both invariant and
changing facts.

## Soundness argument for completed analyses

Assume validated, disjoint slices and correctly described program
environments. Order facts by inclusion of represented concrete values.
Each instruction starts unreachable. A first incoming row makes it
reachable and later merges can only lose constants. Every pending bit
denotes one row to revisit. Clearing a bit before processing allows the
same row to schedule itself on a back edge. For a self edge the merge
reads each column before writing that column, and the destination value
has already been computed. A branch changes no register, so updating its
first successor cannot change the row sent to the second successor.
The count of set bits changes only on bit transitions. At successful
termination every transfer is included in its successors. A budget
failure gives no such guarantee and the emitter discards the result.

For a fixed final summary table, prove coverage of any finite successful
execution by induction on its maximum nested call depth. At depth zero
the entry initialization and [local transfers](../facts/README.md) cover
each step by induction on the executed prefix, including loop iterations.
For the inductive step a returning call either has no matching context,
which contributes an unknown value, or the callee matches the environment
constraints. The latter's execution has smaller depth. Its return register
is covered by the row at that return and therefore by the final summary,
which joins all reachable returns. The caller continuation consequently
covers the actual returned word. A nonreturning or failed call has no
successful continuation to cover. The same prefix argument covers facts
before failure. The outer sweep only widens summaries from no return to
one value to unknown and stops after a sweep with no changes. All rows
in that sweep use the final summaries. This argument assumes execution
of the source algorithm as written. The local AnTT proofs leave its
storage invariants and recursive argument to be mechanized.
