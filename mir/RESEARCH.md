# Mixie research plan · A verified Rattle optimizer that can improve itself

**First priority. Make the optimizer's own analysis code a legal input to
the same analysis, then demonstrate a useful optimization on that code.**
Use the existing Words subset of Rattle MIR for the first experiment.
Keep the tree specializer as a reference and the native backend as a check
on whether the design can actually run.

The decisive experiment is to give Mixie the implementation of its own
analysis, obtain a faster or smaller analyzer, and use that returned program
on a previously unseen client. Both the original and the generated analyzer
must preserve the client's semantics. We should be able to trace the
improvement to a fact the analyzer proved about itself.

[Milestone A](REFLECT.md) is complete. [Milestone B](ABSTRACT.md) has a
universal reference theorem and a Words implementation checked per
installation. [Execution proofs](EXECUTION.md) cover successful runs.
[Universal import](IMPORT_TOTAL.md) proves success and agreement for
every fitting admitted input. [Optimizer proofs](OPTIMIZER_TOTAL.md)
cover all instruction transfers and complete straight-line tables.
[Recursive branches](BRANCHES.md) covers nested dynamic tests and
stability across all positive generations of the counting optimizer
at budget 3. [Control proofs](CONTROL.md) cover known tests and live
loops for eligible children. [Complete execution](MIXED.md) composes
those proofs and resource bounds through the whole optimizer. The next
proof will connect the packed planner to the semantic pass universally.
We also ran the fixed-configuration experiment from C. The independent tree-height
conjecture below remains open.

For the immediate work, jump to the [first development cycle](#6-first-development-cycle).
The sequence is A → B → C for optimizer self-application. D tests the
stronger specializer interface. E can start after C, independently of D.
The two proofs in section 4 can begin alongside A.

## 1. What we have to build on

| Existing result | What it establishes | Question still open |
| --- | --- | --- |
| [Stage](src/Stage.antt) and [the packed projections](PROJECTIONS.md) | The tree specializer implements its specification. Its generator, compilers and residual programs work in succession. | Can a specializer that handles the optimizer's control flow and memory do the same? |
| [Unified](UNIFIED.md) | The shape optimizer optimizes itself, reaches a syntax fixed point and saves two syntax visits per dynamic node. | Can facts computed across assignments, joins and loops improve the analysis that computes them? |
| [UnifiedPlan](src/UnifiedPlan.antt) and [Phases](src/Phases.antt) | Search, rewrite and the installation decision agree with the reference DP schedule and preserve answers for every plan and budget. | Can one executable optimizer perform the whole transformation from encoded input, including prefix construction? |
| [Words](src/StageProgram.antt) and [the bootstrap](BOOTSTRAP.md) | We can represent the evaluator as six functions, generate their MIR and check agreement with the seed. | Can the optimizer read and rewrite the actual operands, control flow and functions of its own implementation? |
| [Packed native proof](PACKED_NATIVE.md) | A 32,768-byte ELF executes a closed recursive example using all six functions. Every modeled normal exit reports the expected child handle. | Can we derive sufficient resources, compose calls and verify a meaningful result for a family of inputs? |

There are two distinct gaps. The shape pass accepts its own syntax.
The DP pass consumes a `Summary.Plan` and produces a `Phases.Schedule`.
A schedule is not generally another optimizer. Giving the DP pass its
own bytes as if they were a plan would have no defined meaning.

The other gap is semantic. [SummaryWords](src/SummaryWords.antt)
emits a loop and the existing proofs preserve the resulting Words program.
We still need to prove that running that program implements the scheduled
scan. A perfect native proof for the evaluator would leave this gap open.

## 2. Choose the smallest language that can carry the optimizer

### Why test the current tree calculus first

[Stage.run](src/Stage.antt) folds a fixed residual program over its
input. [Stage.interpret](src/Stage.antt) also folds over a separate static
tree. [UnifiedPlan.select](src/UnifiedPlan.antt) currently invokes several
programs in succession from AnTT. These are three different capabilities.

A useful research question is whether a single residual program V could
provide arbitrary application on an ordinary pair of syntax and input.

```text
run V (pair p x) = run p x                 for every p and x
```

**Proposed separation argument.** Measure tree height through quotes as
well as binary nodes. For fixed V, try proving by induction that one
evaluation step increases the maximum height of its inputs and recursive
answers by at most a constant depending on V. Check every primitive,
including select and rebuild. Induction over the dynamic fold should then
give a linear bound in the input height for `run V`.

Now define two families using the existing constructors.

```text
p(0)   = loopL                    x(0)   = arg
p(n+1) = later wrap p(n) arg      x(m+1) = later pair x(m) arg

run p(n) x(m) = quote applied n × (m + 1) times to arg
```

The left recursive answer starts at `arg`. Each node on the left spine
adds n wrappers. With m = n the paired input has linear height and the
answer has quadratic height. A temporary AnTT check against the current
definitions gave quote depths 2, 6, 20, 72 and 272 for n = 1, 2, 4, 8
and 16. The general upper bound and separation remain to be proved.

This would rule out that **particular** single-fold application interface.
It would leave open a fixed scheduler, staged compilation, a different
encoding or an explicit bounded evaluator. It does not challenge the
existing projections. Do not spend a research cycle trying to encode
general application before testing this bound.

### Proposed architecture

Keep [Stage.Tree](src/Stage.antt) for specialization laws and generated
tree programs. Use [Words.Code](src/Words.antt) as the first executable
language for the general analyzer. It already has assignments, branches,
loops, calls and an arena. Its meaning comes from Rattle's own denotation.
Use the same language for the analyzer and the programs it accepts.

[StageWords](src/StageWords.antt) carries operands in opaque `Fields` atoms. Dispatch specialization can copy them.
[ReflectCodec](src/ReflectCodec.antt) makes the locals, immediates,
instruction tags, function references and control structure visible as
ordinary words. Its decoder recovers the existing Words module. Measure
the eventual analyzer before changing the arena size or handle widths.

**How returned programs run.** A Words function calls a statically named
callee. Returning a handle to data does not install a new MIR function.
For A through C, allow an explicit build boundary. Decode only the returned
bytes, prove which module they denote, compile that module with the
existing verified path and run the resulting artifact. A host may invoke
the tools but must supply no missing decisions or replacement code.
For a single-process claim, require a verified interpreter for the
returned representation, or a separately proved linking mechanism.
The existing tree evaluator can run returned Stage programs. It cannot
directly execute arbitrary Words modules stored in its arena.

**Decision rule.** If the subset cannot express a necessary part of its
own analyzer, produce the smallest failing program. First try an ordinary
Words library routine or a representation change. Extend the subset only
with a semantics, a proof rule and a regression that needs the feature.
Avoid a privileged instruction that performs analysis, specialization
or execution of an arbitrary program on behalf of the optimizer.

## 3. Development sequence

### A. Establish a common program representation

**Complete.** [The inspector and proof](REFLECT.md) meet the pass condition
below. The inspector occupies 110 words and all six evaluator bodies
occupy 1,208. Each fits in the 32,768-word input region. The caller
supplies a length and a canonical input location. The decoder at the
build boundary checks syntax. The walker copies and counts tags in MIR.

* Specify a well-formed module with function signatures, local bounds,
  operand types, valid call targets and structured control. Separate
  read-only program data, scratch and output regions. Specify whether
  sharing is observable and reject malformed roots, cycles and bad indices.
* Prove `decode(encode P) = some P` on this subset. For arbitrary accepted
  bytes prove well-formedness and safe access. Existing representation
  witnesses concern already represented inputs.
* Write a traversal in Words that copies a program while counting its
  branches. Run it on itself, on the interface of the six-function
  evaluator and then on all six bodies. Return the rebuilt root and count.
  Derive the output from initial bytes. Compare decoded syntax, allowing
  fresh addresses and different sharing.

**Pass condition.** The traversal consumes its own unmodified encoding,
including its own calls and memory operations. Its copy decodes to the
same module and runs on a second input. Require a disjoint output region,
so returning the input pointer fails. Mutate a live immediate, a register
index and a callee ID in otherwise well-formed examples and require the
copy to reflect each change. No host lookup supplies operand
values or reconstructs missing output instructions. Report actual space
and the first source of failure if it exceeds the current arena.

### B. Build the first abstract interpreter over that representation

**Status.** The [implementation and evidence](ABSTRACT.md) cover the
acceptance examples below. Steps 1–3 have universal proofs. In step 4,
[the frame contracts](FRAMES.md) prove the actual MIR for state
initialization, copying and joining, including the exact retry bit.
The complete analyzer uses translation validation. Each installed result
must decode and agree with the reference on the entire function table.
The remaining obligation is to derive that agreement from execution on
arbitrary admitted bytes within the resources of the implementation.

Start with one forward analysis. A reachable state maps each supported
local to a known typed constant or unknown. Represent unreachable control
separately. At a join retain only facts that hold on every incoming path.
Assume unknown loads and call results at first. Preserve stores, reads,
calls, reservations, faults and their order. Make no alias assumptions.

```text
if dynamic then k = 7 else k = 7
if k == 7 then use(x) else slow(x)
```

The second choice should disappear. Changing one assignment to 8 should
keep it. Preserve evaluation of any operation that could fault or change
state, including the comparison temporary when live. This example tests
information flowing through a join, beyond a literal dispatch case.

1. Prove transfer and join soundness against Rattle locals and execution.
   Reuse [Effects.Valid](src/Effects.antt) and [Drive](src/Drive.antt).
2. Check entry and edge obligations for a proposed invariant at each
   program point. Require an inductive post-fixed point at loop headers.
   A bounded search that stops early must retain the original region
   or report failure. Never treat its last approximation as stable.
3. Prove each allowed rewrite under the invariant, then compose it over
   the module. First preserve the exact effect trees where possible.
   Document any weaker observation relation needed for changed call
   structure before allowing such a change.
4. Implement transfer, join, iteration and rewriting in Words. Prove
   agreement with the reference algorithm. An independently checked
   candidate is a useful intermediate result. The implementation theorem
   remains required for self-application.

**Pass condition.** Check the two join cases, a loop whose entry fact
becomes false on the second iteration, a loop with a genuine invariant,
a call that changes shared memory, and an unreachable faulting arm.
Mutated facts and an omitted back edge must fail validation. No special
case may recognize the test program.

### C. Make self-application an experiment that can fail

**Experiment.** The first analyzer kept all its branches. With a fixed
choice of whether to count analysis rounds, the analyzer removed one
branch from its own loop. Disabling the counter reduced the encoded
module by 28 words. The rebuilt versions agreed on the client images
and each reached a checked MIR fixed point at budget 3. This establishes
the configuration case with per-image validation. The general producer
theorem and an unconditional improvement remain open.

Let A be the complete executable pass from B. Write `Opt(A,P)` for the
decoded module returned by running A on the encoding of P under a fixed
policy. The actual run must read its own code as input.

```text
F = Opt(A,A)
R = Opt(F,P)

behavior(F, P) = behavior(A, P)
behavior(R, x) = behavior(P, x)
```

The first equation compares optimizer results on encoded clients, using
decoded outputs and the specified failure behavior. The second compares
client behavior on ordinary inputs. State resource assumptions explicitly
at both levels. Prove the semantic statements for every well-formed client
in scope. Check exact syntax agreement separately for deterministic runs.

**What makes this useful?** Identify an actual branch or repeated decision
inside transfer, join, iteration or rewriting that F eliminates. Compare
A and F on held-out clients. Build F only from the returned bytes using the explicit build boundary
in section 2. Record the cost of constructing F, subsequent analysis work,
cumulative allocation and output size. An identity transformation satisfies
semantic preservation but fails the improvement test.

If A has no useful unconditional facts about itself, record that result.
Try specializing A to a declared analysis configuration, such as a fixed
abstract domain or supported opcode set, leaving client programs dynamic.
Compare with A under exactly that configuration. Report this separately as
configuration specialization. If facts are lost across calls, add only
the first interprocedural summary justified by the failed experiment.

### D. Turn the optimizer into a self-applicable specializer

An optimizer that takes a program is only part of the desired interface.
The next operation binds a static input, leaves a dynamic input open and
returns executable residual code. Require S itself to belong to the same
supported Rattle subset. Use a uniform representation of static data,
dynamic arguments, emitted programs and failures.

```text
execute(S(P,s),x) = execute(P,(s,x))

G = S(S,S)       C = execute(G,I)       R = execute(C,p)
execute(R,x) = execute(I,(p,x))
```

Here S(P,s) means running S to completion and decoding its output.
Prove residual well-formedness, the meaning of the static argument and
the resource premises at every arrow. If specialization runs out of its
own budget, return an explicit failure or generate a checked wrapper
that still binds s. Returning the original two-input program unchanged
would violate the residual calling convention.
Specializing a static program must expose its instruction tags and operands
to analysis. An implementation that merely packages the original interpreter
with its static argument must fail a separate residual-code test.

**Pass condition.** Derive all intermediate programs from one initial
memory and run at least two generated clients on multiple inputs. Include
a control that changes the source and a client unknown when the generator
was built. Compare with [the existing projection fixture](PROJECTIONS.md),
then specialize an interpreter containing a loop and a memory access.
Check that a selected static dispatch vanishes and a dynamic test survives.

### E. Integrate the complete DP optimizer as a demanding client

Use the common executable language to drive the already proved tree
passes. Encode `steady` and `once`, derive width and initial facts from
the plan, and construct the searcher, prefix, repeating updates and
installation decision in the executable. Carry returned roots through
one arena. The reference remains [Phases.optimize](src/Phases.antt).

Prove exact schedule agreement for every plan and budget in the supported
encoding, then reuse the existing value and condition-count proofs.
Distinguish a failed read, an exhausted search, an unprofitable fixed
point and a profitable depth-zero hit. Test simultaneous swaps and short
inputs that terminate during the startup prefix. Keep the existing
first-stable-depth policy as the control when evaluating new policies.

**Pass condition.** A and F can both process the DP optimizer itself.
Run the resulting optimizer on the same fixtures, then the 55 supported
plans. Show which decisions the analyzer changed in its own implementation
and which it changed in the DP client. A proof about one does not imply
a useful improvement in the other.

## 4. Verification work that should proceed alongside the optimizer

### Resources and continuous execution

Start during A. Generalize the [native memory proof](native/packed/Memory.antt)
to capacity N. Derive a reusable contract for one invocation and a sequence
of invocations. Preserve old roots, the pool and unrelated blocks. Track
the cursor, scratch region, return handle, access history and maximum
active frames. Count repeated visits to shared nodes. Add allocation
across sequential calls, but take the maximum of their stack peaks after
accounting for the caller. Record whether scratch can be reused.

A 16-bit handle permits 65,536 indices. A smaller physical arena needs a
proved bound **before** its first out-of-range access or an earlier guard.
The existing 65,537 exhaustion marker alone cannot protect a smaller block.
A returned 8 is ambiguous without checking the cursor. Test exact fit,
one word short, a second call after exhaustion and a denied frame. Separate
a safe refusal, a fault and a successful result.

Use the current four-call [shape optimizer](src/UnifiedRun.antt) as the
first continuous driver. It exercises code returned as data and code
without requiring a new analyzer. Then run C and D through the same driver.
Prove existence of a successful path with adequate resources and safety of
all permitted paths separately. The [native theorem](native/packed/Observed.antt)
about normal exits does not imply progress or termination.

### Close the scan-to-MIR gap early

Start independently of C. Target the existing wrapping 64-bit model.
For supported schedules prove that [SummaryWords](src/SummaryWords.antt)
implements [Phases.execute](src/Phases.antt) on the specified memory
layout. Work from expression evaluation and scratch preservation to
simultaneous bank updates, guarded prefix, reverse traversal and loop
invariant. Cover empty inputs, signed comparisons after wrapping and
unaltered input memory. Relate the final answer to slot zero.

This is the most direct route to a new end-to-end **client** result.
Choose `three-strides` for two startup phases and `minimum-credit` as a
no-change control. Prove the MIR result for all inputs satisfying the
layout contract. For the native step, specify what is observable before
choosing the wrapper. An eight-bit exit status cannot establish an arbitrary
64-bit answer. Use a proved full-width output channel or state a narrower
observation theorem.

### Evidence for each release

Retain the source program, generated programs, input encoding, accepted
proofs, negative tests, limits, exact ELF, byte comparison and kernel
dependency reports. Identify the trusted reader, native extensions,
machine assumptions and any host orchestration still present. No claim
about arbitrary Rust MIR follows from the Words subset. The existing
[proof checker](DIRECT.md) remains the long-term integration client.

## 5. Experiments and stopping rules

The [current DP baseline](RECURRENCE.md) covers 55 of 220 problems.
Among the 25 changed programs, executed conditions fell from 86,082 to
58,415 while rendered C grew from 53,161 to 68,394 bytes. These counts
motivate measuring both work and size. Measure native time separately.

| Question | Comparison | Decision |
| --- | --- | --- |
| Does the analyzer help itself? | A and F on identical held-out modules, with the same facts, limits and outputs | If F saves no analysis work, identify where facts are lost before adding a richer domain. |
| Does specialization pay for itself? | Cost to build F plus N uses versus N uses of A, for varying N | Report the break-even point or that none was observed. Count failed attempts. |
| Does the optimized client improve? | Unoptimized client, current shape pass, A and F, all through the same backend | Track executed tests, memory operations, emitted bytes and native timings separately. Investigate regressions by client. |
| Can proofs scale? | Fresh and cached checks on increasing module size, sharing and call depth | Record time, peak memory and proof size. If replay dominates, switch to compositional certificates before growing the benchmark. |

Use the saved 55-plan corpus as a regression set. The current report has
widths 1–10 and startup lengths 0–3. Include `choose-four` as a code-growth
stress case and `climbing` for wrapping arithmetic. Keep unseen synthetic
control-flow clients separate from the fixtures used to design the pass.
Expanding to a grid DP or all 220 tasks can wait until the underlying
transformation and lowering have a continuous proof.

## 6. First development cycle

| Order | Deliverable | Review question |
| --- | --- | --- |
| 1 | Freeze the supported Words syntax, memory ownership contract and analyzer input/output examples. Save the quote-depth experiment and prove or refute the linear-height bound in a small independent module. | Which parts require a driver, and which fit the current folds? |
| 2 | Prove the module codec and run the self-copying branch counter. Measure its own footprint and that of the six evaluator functions. | Can executable code actually inspect and rebuild its own operands? |
| 3 | Prove and implement the two join cases in B. Run the same transfer on the analyzer's code and inventory opportunities before implementing a full worklist. | Is there a real optimization target inside the analyzer? |
| 4 | Review the smallest missing capability, resource data and a first expression-lowering lemma. | Continue with loops and self-application, change representation, or specialize the analysis configuration? |

Step 3 is complete. The review in step 4 identified the dense state
and merge proof as the first missing link. See the [proof plan](ABSTRACT.md#next-proof).
Keep the tree-height question in step 1 separate from this work. The longer-term success criterion is one
verified executable that produces a better optimizer from its own code
and uses the returned optimizer to compile a new client.
