# Acceptance criteria

1. Consume and return upstream RattleLanguage.Syntax.Body. Prove equality of
   RattleDenotation.Denotation.run_body trees for every agreeing local state,
   context and type list. Keep unsupported statements untouched.
2. Exhibit a closed family of typed Boolean decision tables. Prove that
   specialization of emitted MIR equals emission of the residual code,
   and prove what running each emitted output bit actually returns.
3. Represent the specializer by ordinary MIR in the same family. Run it
   on encoded source and static inputs. Relate its output to the actual
   syntax of the specialized body. Derive and check all three projections,
   including the generated compiler's behavior on every dynamic input.
4. Evaluate concrete witnesses, test a wrong result, and recheck with
   both kernels from a fresh cache. Document representation costs, limits
   and remaining requirements for integration into the production compiler.

## Recursive and effectful MIR

Target the checker pattern of a tag test, an arena read, a recursive call and
a mutable scope update. The proved kernel's check.rs uses these operations in
body, sort_of_pi and telescope. Start with hand-written MIR. A verified
translation from that Rust source to MIR is a separate dependency.

1. Specialize directly over upstream bodies without tabulating inputs. Track
   Boolean path facts. Prove branch elimination, including nonempty tails,
   and preserve all results, faults and effects. Invalidate destinations of
   writes and calls. Do not cache the contents of mutable memory.
2. Descend into loops with fresh assumptions. Traverse function tables once
   by function ID and leave recursive edges intact. Prove equality of enter
   for every invocation, including foreign, recursive and indirect calls.
3. Lift the proof to RattleMachine steps in both directions. Check initial
   states, outcomes, traces, deadlock and unbounded runs. Do not assume that
   a recursive call terminates, that pointers are disjoint or that a frame
   reservation always succeeds.
4. Exercise a recursive example with memory, a helper and branch elimination.
   Check overwrites, invalid reads and changed memory. Reject an unsound
   transformation. Run the prior projection suite and both AnTT kernels.
5. Keep the scope of self-application explicit. The Boolean table theorems
   do not automatically apply to this pass. Before using the real kernel,
   validate its lowering, representation, runtime and acceptance behavior.

## The record-label gate and recursive scope checks

1. Preserve check_rec's length guard. Compare labels in order through
   child handles and u64 aux words. Test the real Rust same_labels on
   trees made by the proved kernel's store. Use a separate dense memory
   representation in MIR and test invalid handles, order and high bits.
2. Execute a MIR loop with real loads, a first-mismatch exit and zero
   iterations on empty records. Require a checked result before using
   a fixed record comparison as a constant. Keep the memory assumption
   explicit and refuse faults, unknown effects and exhausted fuel.
3. Exercise recursive type checking under binders. Include a mutable
   scope, successful and failing lookups, and restoration when unwinding.
   Separate the fragment's acceptance rule from the full AnTT kernel.
4. Check positive and negative witnesses and re-run both kernels.

## Dependent checking and specialization

1. Build a bidirectional fragment with de Bruijn syntax, closures, fresh
   levels, universes, dependent products, annotated terms and application.
   Check the expected type as well as the term. Separate missing resources
   from mismatches. Produce evidence for successful checking.
2. Exercise substitution through intervening binders, type-valued beta
   reduction, comparison under products, ill-formed domains, wrong indices
   and wrong families. Compare declarations with AnTT itself.
3. Lower the open application rule for a unary indexed family to memory
   and direct calls in MIR. Resolve the saved family and argument in their
   respective environments. Require failed reads to block specialization.
4. Connect source checks, certified execution and generated code for a
   finite interface. Mutate the implementation and require the proof to
   break. Run both kernels and preserve the earlier projection tests.

## From packed store words to MIR normal forms

1. Read the store's actual tag, FULL, SHORT, TASK, address, auxiliary
   and arity layout. Use sparse immutable word snapshots at byte addresses,
   including four-byte aligned nodes. Require evidence for each reachable
   field, constructor, child and left-associated step of a flat application.
   Refuse missing data, unsupported forms and exhausted traversal.
2. Translate the recovered syntax to indexed columns. Check the placement
   of every child against that syntax before trusting the translation.
   Use actual Rust heaps for both lasting and task nodes. Compare the
   translated tree with independent expectations and mutate the layout.
3. Run a recursive MIR normalizer with delayed argument closures, lexical
   environments, fresh levels under binders, and a writable output buffer.
   Normalize arguments of neutral heads and both sides of products. Exercise
   capture, argument order, annotations, resource exhaustion and bad reads.
4. Require the exact output from a replay of Rattle's memory operations
   to agree with the source evaluator and readback. Connect packed examples
   to a specialized decision, check against the proved kernel, and run
   both kernels on the full proof project. Record the representation and
   trust boundaries separately from differential tests.

## Runtime closures, definitions and point elimination

1. Start normalization at a packed CLO or WCLO. Decode its text,
   resolve only syntactically loose indices through the packed environment,
   seed MIR frames with levels or closed suspended terms and open binders
   above every captured name. Check missing captures, holes and shadowing.
2. Link monomorphic transparent DEF references against the exported global
   rows. Require a body, a closed scope, no seal and matching level arity.
   Unfold in MIR with a fresh lexical environment and the pending arguments.
   Refuse missing, opaque, cyclic and out-of-scope definitions.
3. Start with one unindexed sort, no parameters and two point constructors.
   Cover both a Boolean and a unary recursive natural. Validate the relevant
   fields of the derived declaration. Reduce saturated ELIM and CASES
   applications in MIR, including a delayed recursive hypothesis. Test
   wrong families, constructor arity, argument order and recursion.
4. Require replay of the actual MIR run and exact agreement with a separate
   source evaluation. Differential-test the pinned proved Rust kernel, use
   a combined example as specialization input, mutate the implementation,
   and run the previous suite and both proof kernels in a clean cache.

## Checking global definitions and eliminators

1. Preserve the eliminator's universe argument through decode, placement
   and conversion. Retain the motive, methods and argument of an open
   elimination so conversion can compare types under a binder.
2. Generalize the existing bidirectional typing rules over a packed
   signature. Check a referenced global's actual declared type and
   closed body recursively in the empty context, with a proof tying both
   to the row. Bound cycles by fuel. Derive the eliminator telescope from
   a checked two-point shape and check its formation. Test both a second
   point and a recursive field with a dependent induction hypothesis.
3. Recheck all six Rust definitions, including witness at the open type
   choose n. Check malformed motives, levels, fields, methods, recursive
   hypotheses, hidden dependency changes, cycles and exhausted runs.
4. Specialize a check of the two branches of witness. Run the motive
   applications in MIR, compare them to the proposed constructors, and
   demand agreement with checking the whole declaration before generating
   code. Compare all four combinations against the proved kernel. Mutate
   the checker, then rerun the previous suite and both proof kernels.

## Indexed families and open elimination

1. Build a real Vec A n in the proved Rust kernel. Check the packed
   parameter, natural index, constructors, predecessor index of the tail
   and successor target. Derive and check the dependent telescope from
   this schema. Test index and parameter disagreement independently.
2. Extend normal forms, packed decoding, placement and conversion.
   Preserve blocked eliminations under binders in recursive MIR, including
   nested continuations, universe levels and later arguments. Exercise both
   original recursors and the vector recursor, including recursion that
   becomes blocked at an open tail.
3. Recheck live Rust definitions and compare the inferred eliminator type
   and full normal forms with upstream reduction. Require actual MIR replays
   and independent evaluation. Specialize a finite indexed checking problem
   and test positive and negative decisions against Rust.
4. Mutate the implementation and image, check failure on exhausted resources,
   then run all regressions and both kernels from a clean cache.

## Direct kernel specialization

1. Trace the compiler boundary in the pinned checkout. Identify which
   checker Cargo builds, get its actual MIR and locate a binding-time
   choice that persists through recursive calls. Preserve the checker,
   its wire format, refusal paths, stack checks and trusted dependencies.
2. Build an isolated rustc driver for that exact toolchain. Give immutable
   Boolean arguments two versions, fold their branches and redirect direct
   calls justified by a literal or the caller's known argument. Retain the
   original for dynamic calls. Use a private build directory and leave
   the sibling checkout and stock binaries alone.
3. Record the original and residual control decisions, including call
   edges, and check them against the verified mode specialization rules.
   Distinguish the proof about projected decisions from the trusted
   Rust MIR adapter, effects, and code generation. Mutate the evidence.
4. Link a complete antt-core and run it on real proof objects. Require
   agreement with stock on success and a genuine type error, exercised
   recursive edges and eliminated tests. Report scope and reproducible
   commands. Do not treat compilation alone as a passed benchmark.

## Whole evaluator transformation

1. Treat the two rustc listings as separate inputs. Extract every block
   of every versioned function and of every additional caller that changed.
   Preserve block order, dynamic operations, all call operands, return
   destinations and cleanup edges. Intern unchanged text by exact equality.
   Keep the existing whole-file check for unmodified surroundings.
2. Define a graph specializer and a machine in AnTT. Keep the immutable
   mode in the activation, separately from mutable state. Allow arbitrary
   memory effects, choices, callbacks, failure and unwind. Resolve only
   switches on that mode and calls with a known actual. Use explicit
   stacks, with return and exceptional continuations.
3. Prove a lockstep invariant on active and suspended frames and identical
   observable state at every step for every input and sequence of choices.
   Require exact equality of the complete emitted and computed tables.
   Instantiate the generic proof on the actual evaluator.
4. Exercise recursion with memory and cleanup, mutate a non-mode effect,
   a return or unwind edge and a call target, and require proof rejection.
   Rebuild the checker, check the fresh certificate with stock and
   specialized kernels and rerun the previous suite. Document the
   extraction, mode immutability and Rust semantic assumptions separately.

## Typed Rust MIR translation

1. Export a second view of optimized MIR before mode classification.
   Keep the physical function IDs, types, local access information,
   switch tables, call arguments and both continuations. Compare shared
   statements in rustc and retain the independent listing checks.
2. In AnTT validate the mode slot, uses, signatures and call operands.
   Resolve physical IDs and lower typed terminators to the graph model.
   Give the source a separate execution rule reading actual operands.
3. Prove agreement for a step and for every time index with the same
   memory effects, choices, stack and failures. Compose with lockstep
   and check both concrete images against the saved checker graph.
4. Regenerate the typed proof on a fresh build. Reject mutations to
   the type/use data, operand and control flow. Recheck the proof cache
   with the stock and specialized kernels and observe both versions.
   Document what remains trusted in the Rust adapter and effect model.

## Native interpreter MVP

1. Measure the stock and specialized proved kernels on one fresh cache.
   Use warmups, alternating order and repeated single-worker runs.
2. Add verified constant opcode dispatch to the general Rattle MIR pass.
   Give a small structured register language a MIR interpreter. Keep
   control nesting and operand descriptors static and all values,
   recursion, dynamic conditions and array contents dynamic.
3. Produce an exact residual certificate per input, use whole-program
   preservation for arbitrary inputs and check that no dispatch remains.
   Lower the checked residual to C and x86-64 with an explicit trust
   boundary. Reject invalid source and deliberately false certificates.
4. Differentially test a runtime interpreter, compiled code and handwritten
   C on seven workloads. Compare return values and memory. Report timings,
   code size, specialization and proof costs and any missed targets.

## Self-application for Words

1. Move from bounded Boolean tables to a first-order structural tree
   language with Rattle operand data and named node constructors. Prove
   specialization by fold fusion. Exhibit the specializer as closed code,
   run it on itself, and check all three projections and self-reproduction.
2. Express the Words opcode dictionary as an object program. Use a static
   tree for control and operand positions. Residual constructors must name
   direct handlers, with calls, memory and loop tests still dynamic.
3. Prove agreement with the existing whole-program MIR pass on arbitrary
   supported Words syntax. Require the exact output from executing the
   generator and compiler, with the original MIR outcome theorem. Keep
   the tree evaluator separate from the target machine semantics.
4. Exercise the generated compiler on the native suite and recursive
   summaries. Check changed interpreters and reject damaged generated
   code. Recheck all the proofs with both kernels in a fresh cache.
