# Bootstrap proof audit

## From packets to execution

[Flow](../checked5/Flow.antt) checks encoding, signatures, word and register
bounds, reachable program counters and the operation selected at each step.
It derives equality of trees for independent fallback continuations. A path
cannot end by exhausting symbolic depth. Static slots are in range and every
reachable instruction lookup has its own bounds witness.

[Direct](../checked5/Direct.antt) relates tree observation to a separate
instruction interpreter by induction on runtime fuel. It handles all ten
call-free opcodes. Each instruction consumes one step. Reads see the
original arena, and only return commits the staged prefix. The observation
includes the returned word, status, count and the entire memory function.
[Entry](../checked5/Entry.antt) checks the finite list and span domains.
It returns INVALID with unchanged memory on a bad call. Memory equality
on the 65,536 arena indices follows from equality of the functions.

The checks apply to single-variant, fully bound word packets with forward
edges. The kernels check concrete packet reconstruction and the derived
laws. The bridge still has to transmit the right bytes, and type checks on
host objects happen before the model. The Python [reference evaluator](../semantics/reference.py)
and [linked runner](../residual/runner.py) are independent implementations.
Their agreement with the model is tested. Their Python source is outside
the kernel proof.

## Generator and compiler execution

The [entry proof](../graphlaw5/README.md) determines the exact call,
argument order and cost of the source and installed entry on every
admitted tag. It quantifies over mutable heaps, all slice identities and
lengths, fuel and shared callee behavior. The Python bridge checks that
the linked helpers agree and cannot re-enter the specialized entry.
The proof of those entries does not require the generic lockstep
invariant as a premise. The bridge from Python to AnTT and the semantics
of the unaltered helper bodies remain trusted for execution.

[Composition](../compose5/README.md) checks native and machine replay words
and transports the direct B1 law across concrete compiler and target
equalities. The kernel checks the values supplied by the replay, while
the host establishes their origin.

## Producer obligations

The [decision functions](../emitter/rewrite.rt) have production Rattle
theorems. Their contracts establish which facts authorize a rewrite and
which arm a known value selects. They assume the caller supplied the
correct facts. [Template binding](../templatelaw5/README.md) establishes
the request identity at the list level. Connecting every successful call
to the certificate requires loop invariants for image and request layout,
worklist propagation, fact storage, emission and publication. See the
[source proof boundaries](../producer6/README.md). The native executable
continues to use the diagnostic build path.

## Production execution proof

The [seventh wave](../producer7/README.md) derives the specialization
law for the pinned lowered producer. It uses symbolic execution of
the loop bodies and a [written argument](../producer7/PROOF.md) for their
composition. Both kernels check trace stability, entry inclusion and
the final equality under the local premises. The premises about the
production trace are discharged outside the kernels. The native driver
is compared with the lowered machine on a finite corpus.
