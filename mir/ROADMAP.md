# Rattle Mixie development roadmap

The [source bootstrap and verifier plan](SOURCE_BOOTSTRAP.md) tracks the
next six milestones and the first eight parallel assignments.

**[A verified client demonstration](BITCOUNT.md) is complete.**
Mixie optimizes its own MIR and specializes a runtime bit selector.
The same input program yields a population counter and a zero counter.
Both kernels prove the mathematical answer and unchanged memory for
every 64-bit input. Run `make -C mir bitcount`.

**Research milestone A is complete.** The [self-copying inspector](REFLECT.md)
reads its own 110-word Words module, counts three branches and produces
a disjoint executable copy. Its universal theorem covers all fitting
modules. Run `make -C mir reflect-test` to use the rebuilt program on all
six evaluator bodies.

**Research milestone B has a verified reference and a checked executable.**
[Abstract interpretation](ABSTRACT.md) proves equality of Rattle effect
trees under constant propagation, joins, loop iteration and branch
elimination. The 13-function Words analyzer reads its own image and
removes a configuration decision from the loop solver. Both configurations
reach a checked MIR fixed point. Run `make -C mir abstract-test`.

**The frame operations have universal execution proofs.** The
[frame milestone](FRAMES.md) connects dense memory to sparse facts and
proves the MIR for initialization, copying and joining, including the
changed bit. The generated tables for all three analyzers pass the link check.

**The [MIR bootstrap](STACK.md) runs through Linux x86-64.**
The importer rebuilds itself from admitted MIR events. The analyzer
optimizes itself and the importer. Translation validation now supports
relocated Boolean and address locals. A universal one-bit solver proof
covers all MIR tables. Direct execution proofs cover the output copy,
subtree scan, frame operations and the decision and exhaustion suffixes.
RattleMini compiles the returned analyzer. Safety transfers from its
original table with the same wrapper. Run `make -C mir analyzer-native-verify`.

**[Recursive execution](EXECUTION.md) is verified for successful runs.**
The kernels execute both producers, including their recursive calls and
stores. The proofs recover the installed program from the final bytes
and cover two calls sharing the native analyzer's arena before relocation.
For arbitrary subsequent inputs, the rebuilt importer and optimizer
preserve every returning replay and caller bound in both directions.
The importer writer and optimizer operand step have direct proofs for
all inputs satisfying their bounds.

**[Universal import](IMPORT_TOTAL.md) is complete.** The six-function
importer, its rebuilt copy and the optimized importer have successful MIR
paths for every fitting admitted table. The proof derives a caller bound,
preserves input memory and recovers the original table from the final bytes.

**[Abstract transfer and straight-line execution](OPTIMIZER_TOTAL.md)
are proved.** Both 13-function tables implement the instruction and
comparison contracts on all fitting admitted images. For straight-line
bodies the proof also covers the entire pipeline from input alone.
Run `make -C mir specialize-verify SOURCE=mvp/abstract/linear.mir BUDGET=16`.

**[Recursive branching and repeated self-optimization](BRANCHES.md)
are proved for the stated fragment.** A frame overwrite found in nested
arms is fixed. The proof bounds depth, visits and output space on
dynamic branches and derives both producer executions. Every positive
generation of the counting optimizer at budget 3 has the same packed
image and can process any eligible client.
Run `make -C mir specialize-verify SOURCE=mvp/abstract/recursive.mir BUDGET=3`.

**[Known branches and loop retries](CONTROL.md) have entry proofs.**
For both tables the kernels check variable-length output, arm selection,
the continuation signal, repeated trials, cursor rollback and fallback.
The [mixed traversal](MIXED.md) now supplies the recursive calls.

**The [whole optimizer](src/MixProgram.antt) has a structural execution
theorem.** From an admitted input, a trial budget and computable bounds
on nesting and visits, it derives the output and successful execution
of the linked 13-function table. Both self-optimization calls and the
optimization of the importer use this theorem. Every positive generation
inherits it at self-budget 3. Run `make -C mir execution-test`.

**[Universal pass agreement](MIXED.md#why-the-output-is-correct) is proved.**
[LawPipeline.pipeline](src/LawPipeline.antt) identifies the parsed
bytes of every returning optimizer replay with the reference MIR pass.
The proof covers every fitting admitted mixed input. It preserves
outcomes and finite machine executions in both directions.
`Generations.verified` lifts this result through repeated self-optimization.

**Next proofs for the [optimizer](mvp/analyze.word) and native wrapper**

1. Close the gap between certified output and strict re-admission.
   [A checked counterexample](src/LawExample.antt) shows that the
   current outermost final-return check rejects a correct result.
   Track reachable fallthrough through both arms and prove that the
   resulting admission rules preserve the import and execution contracts.
2. Prove restoration of the original local layout for arbitrary admitted
   clients. Today the pipeline checks the layout equations per client.
3. Relocate the arena, account for statics and prove the wrapper's
   initialization, comparisons, launch safety and normal exit.

**Milestones 1 through 3 are complete.** The [upstream proofs](UPSTREAM.md)
cover all six functions. The [packed demonstration](PROJECTIONS.md)
derives a generator, a compiler and two programs, then checks each
program on three inputs. Run `make -C mir projections-test`.

**Milestone 4 is in progress.** [Self-applicable branch analysis](SELF_ANALYSIS.md),
[simultaneous abstract transfer](TRANSFER.md), [bounded search](SEARCH.md)
and [rewriting and profitability](REWRITE.md) all have checked machine
paths with caller-depth bounds per invocation.

## Optimizer self-application and native verification

The [unified optimizer](UNIFIED.md) accepts all Mixie trees, optimizes
itself and proves a strict reduction in its residual syntax visits.
The [native packed evaluator](PACKED_NATIVE.md) uses the same compiler
path as the [arithmetic example](NATIVE.md). All six evaluator functions,
a writable arena and the wrapper are in the verified Linux x86-64 file.
The current entry runs a closed tree computation. The four packed calls
for optimizer self-application still start separately in the proof driver.

## Existing optimizer tests and follow-on work

Run `make -C mir rewrite-test` to check the six-call chain. The generated
compiler consumes the facts returned by search. The resulting Mixie program
rewrites the loop and reports whether it removes a conditional. Both DP
frontends use the same verified rewrite semantics.

Run `make -C mir unified-test` to check the tree-level gate that now
combines search success and savings. It accepts a profitable depth-zero
hit and rejects both exhaustion and no gain. The resulting schedules
agree with the reference optimizer for all plans and bounds.

Once the common representation and analysis are working, use the DP
scheduler as an integration client. The native driver can be developed
independently.

1. Encode `steady` and `once` schedules as trees. Prove that decoding
   recovers the prefix in execution order and the exact loop.
2. Run the new gate on the actual returned search and rewrite handles
   in packed MIR. Preserve the distinction between a read failure and a
   successful fallback.
3. Use the same transfer and rewriter for the startup prefix. Prove
   agreement with [RewriteSchedule.install](src/RewriteSchedule.antt)
   and check short inputs that exit partway through the prefix.
4. Compose generation, search, rewriting and installation in one MIR
   driver. Measure optimizer work separately from the optimized
   program's condition count.
5. Generalize the native arena bound beyond the 16-word example.
   Compute sufficient space from a sequence of checked calls and
   preserve the cursor and live handles between them. Start with the
   four-call shape optimizer under one native entry point, then the
   projection chain.

## What we can already use

* [Stage](src/Stage.antt) proves the three Futamura projections for the
  structural specializer M. [StageTrace](src/StageTrace.antt) transfers
  them to four successful executions on a shared arena.
* [Refinement](REFINEMENT.md) connects actual MIR bodies and Rattle byte
  accesses to the trees. The direct fragment models control and calls.
  The closed example proves all four executions from bytes.
* [Bootstrap](BOOTSTRAP.md) already rebuilds all six functions using
  Words. It checks returned images and exact MIR. The remaining executions
  still need proofs that produce those images from the initial memory.

## 1. Prove one real function end to end (complete)

Start with function 3, `hits`, in [mixie.word](mvp/mixie.word). The
[probe](mvp/Probe.antt) already exercises two concrete symbol cases.
Generalize to every representable form or symbol key and live represented
node in the supported arena.

1. Link the exact generated table. Check the signature, argument order,
   target, local types and function lookup. Enter with the arena pointer
   and two word arguments.
2. Derive the indexed load, pointer provenance, decoding, masks, shifts,
   comparisons, branch and return through upstream `enter` and
   `run_function`. Reuse [StageBytes](src/StageBytes.antt) and
   [StageMatch](src/StageMatch.antt).
3. Construct a [Replay](src/Replay.antt) of that invocation returning
   the bit for `Stage.hits` with unchanged memory. Prove any successful
   replay agrees. Factor out lemmas that the other five bodies can use.

**Exit test.** Both kernels check the general theorem and matching and
mismatching examples for both key kinds. A changed label constant or
inverted branch must break the correspondence proof even when the mutated
body is well typed. Record cold check time and peak memory.

## 2. Connect all six bodies to upstream execution (complete)

Proceed in dependency order. Prove `alloc` for stores, then `apply` for
calls to `hits` and `alloc`, then `evaluate`, `static_fold` and `main`
for recursion. Compose local proofs under continuations to avoid reducing
an entire recursive computation in the kernel.

Keep two proof obligations separate for represented inputs.

* **Existence.** Turn a successful fragment trace into an upstream replay
  with the same result and final block. Apply this to the existing
  [self-application witness](src/StageWitness.antt) as soon as possible.
* **Soundness.** Recover a fragment trace from every accepted upstream
  return. Compose with `StageTrace.universal` to identify the returned tree.
  Account for the ordered reads, writes and calls, including any possible
  extra effects.

An accepted return must pass a final cursor check. On exhaustion `alloc`
writes 65537 and returns 8, which is also a valid handle. Prove the marker
persists. Test the final legal allocation at 65535, the next allocation
and another attempted allocation. Keep faults separate from normal returns.

**Exit test.** Derive an upstream replay of M(M, M) from the original
24 words and prove its result represents the generator. Check the reverse
theorem on the same table. Report the exact assumptions on memory and
frame reservations.

## 3. Check all three projections in one example (complete)

Build a small tree-language fixture with two instructions,
DUP and identity. In [Stage syntax](src/Stage.antt) the fixture is

```text
I       = branch (symbol 0) (later pair arg arg) arg
DUP     = later (label 0) arg arg
ID      = later (label 1) arg arg
```

| Call | Expected tree or behavior |
| --- | --- |
| M(M, M) | A compiler generator |
| generator(I) | A compiler for this language |
| compiler(DUP) | `later pair arg arg` |
| residual(x) | `later pair x x` |

Pack all roots before starting. Prove their representations and thread
the returned handles and bytes through the four calls. Check the one
mode switch, writing zero to slot 1 after the first call. From the same
post-compilation state, run the residual separately on `arg` and
`quote arg`, then also on a nested pair. Compile ID as a control and
check it on the same three inputs.

**Exit test.** Both kernels derive each output from the inputs, with no
supplied result snapshots. A wrong expected output must fail. Lift the
fixture through step 2 to upstream replay.

## 4. Prove when execution succeeds

[SoloSteps](src/SoloSteps.antt) constructs Rattle machine paths from
[bounded replays](src/FrameBudget.antt) and proves that denying a frame
at entry can abort. The projection, analysis and transfer examples
use at most 49 callers per invocation. The larger search and rewrite
examples use at most 97. All require accepted final cursors.
They start each invocation on the supplied block. Connect the invocations
with an MIR driver and prove its initial placement. Derive sufficient
bounds on allocations and maximum nested frames from input sizes. Count repeated visits
to shared trees. Connect replay to Rattle machine outcomes with explicit
resource assumptions and account for failures outside those assumptions.

**Exit test.** Establish machine execution for the four-call example
with checked budgets. Exercise insufficient space and denied reservations
and show neither can yield an accepted result.

## 5. Rebuild Mixie with the verified compiler

Switch to the [Words compiler](src/StageProgram.antt). Its output is a
builder tree. Decode it to MIR, link the table and execute that MIR.
Start with a two-argument addition function, then rebuild `mixie.word`.
Use compositional certificates if kernel reduction becomes expensive.

**Exit test.** Derive the rebuilt table from packed input, check equality
with the seed table and transport the evaluator theorem to it. Run the
same four-call example with the rebuilt table. Keep native comparisons
as independent regression tests.

## After the bootstrap

Return to the [existing proof checker](DIRECT.md). Pick one recursive
evaluator path, document its unsupported operations and close the relevant
[typed translation assumptions](TYPED.md#remaining-trust-boundary).
Compare a valid proof and a corrupted twin, then rerun the full checker
corpus. Track host packing, Rust extraction and native code generation as
separate trust boundaries. Keep the 220-program suite as a regression
measure while the self-application proofs take priority.
