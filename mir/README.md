# Verified specialization of Rattle MIR

[Architecture wall chart and proof index](architecture/README.md) · [Printable PDF](architecture/architecture.pdf)

[Research infrastructure audit](AUDIT.md) · Build costs, proof boundaries and the next Rattle source experiment

[Composing verified optimization passes](PASSES.md) · Follow Paths from
interpreter dispatch to a call-free rolling row, with the original result
and memory proof. Run `make -C mir passes` to replay the chain and compare
its calling convention to Rattle's reference frontend.

[Self-application in AnTT](sol/bootstrap/modular/selfmix/README.md)
builds a compiler generator by specializing Mix with its own syntax.
The generated compilers supply the cursor and byte arithmetic in the
joint proof workload. Run `make -C mir demo-antt-selfmix` to try the
saved generator or `make -C mir verify-antt-selfmix` to rebuild it.

[Production Paths](sol/paths-pipeline/README.md) starts from a recursive
Rattle source file and exports a call-free rolling row. The theorem covers
every pair of natural coordinates with `x + y ≤ 40`, including both axes,
and preserves the initial arena memory. With the [production compiler
installed](WORKFLOW.md#production-paths), run `make -C mir paths-pipeline`.

**Mixie eliminates recursion in [eleven verified challenge programs](ten/README.md).**
The [dynamic programming pass](ten/DP.md) derives nine reverse scans
and two rolling rows from the MIR. Both kernels check each generated
table against its original contract. Run `make -C mir ten-dp` to generate
the tables and compare work, or `make -C mir ten` for the recursive baseline.

For the edit loop use `make -C mir ten-check`. This checks source equality,
admission and installation using a local cache. Run `make -C mir ten-dp`
before relying on a generated table. It independently checks the export
with both kernels and runs the negative and native tests.
Add `CASE=paths` to any of these three commands to select one program.
See [the runner guide](ten/README.md#run-the-checks) for the shared
examples and the separate proof, work and timing fields in each report.

**One 15-function Rattle MIR optimizer runs both passes on itself.**
It folds one branch and reaches a fixed point. The rebuilt optimizer
then converts [Climbing Stairs](STAIRS.md) from exponential recursion
to a linear loop. At 45 stairs both verified runs return 1,836,311,903
in 11,017,871,416 and 49 Rattle transitions respectively.
[See the entry point, proof map and limits](COMBINED.md).

```sh
make -C mir combined
```

**Mixie optimizes its own Rattle MIR, then specializes one bit-counting
loop into two programs. Both Rattle kernels prove their answers for all
64-bit inputs.** [Run the example and inspect the proof](BITCOUNT.md).

```sh
make -C mir bitcount
python3 -B mir/mvp/bitcount.py --run 13 0xdeadbeef
```

The project uses upstream Rattle MIR syntax and denotation. The
[research plan](RESEARCH.md) proposes how to make the abstract interpreter
optimize its own Rattle code. See the [roadmap](ROADMAP.md) for milestone
status and the [original plan](PLAN.md) for earlier acceptance tests.

* [Complete optimizer execution](MIXED.md) derives the returned bytes
  for fitting admitted tables with mixed branches, loops and breaks.
  [Universal agreement](src/LawPipeline.antt) proves that parsing
  those bytes yields the reference optimizer's exact MIR, including
  after self-optimization. [Strict re-admission](MIXED.md#a-correct-residual-can-fail-input-admission)
  can reject a correct residual.
* [Known branches, loop retries and rollback](CONTROL.md) proves
  execution of functions 10 and 11 in both optimizer tables for
  eligible recursive children, including recovery after failed trials.
* [Recursive branches and repeated self-optimization](BRANCHES.md)
  proves both optimizer tables run correctly on fitting clients with
  nested dynamic tests. At budget 3, every positive generation of the
  counting optimizer produces the same packed program.
* [Optimizer execution](OPTIMIZER_TOTAL.md) proves abstract transfer
  for all 16 opcodes and complete execution on straight-line clients.
* [Universal MIR import](IMPORT_TOTAL.md) proves successful execution
  and exact reconstruction for every fitting admitted table, including
  when the importer itself has been optimized.
* [Recursive execution proofs](EXECUTION.md) run both producers inside
  the kernels and recover the installed program from Rattle memory.
  Run `make -C mir execution-test` or `make -C mir specialize-verify`.
* [Executable MIR importer and native analyzer](STACK.md) rebuilds the
  importer from its own MIR, optimizes the optimizer and checks the exact
  Linux ELF. Launch safety for this analyzer remains open.
  Run `make -C mir specialize` or `make -C mir analyzer-native-verify`.
* [Rattle MIR frontend](MIR_FRONT.md) imports function tables, checks exact
  reconstruction and optimizes the analyzer’s own MIR. Run `make -C mir mir-front`.
* [The analyzer frame proof](FRAMES.md) covers the MIR operations that
  initialize, copy and join abstract states, including the changed bit.
  Run `make -C mir abstract-test` to check the original and both rebuilt analyzers.
* [Verified abstract interpretation](ABSTRACT.md) propagates u64 facts
  through joins and loops, checks full MIR effect-tree equality, and
  specializes the analyzer on its own profiling configuration.
  Run `make -C mir abstract-test` or `make -C mir abstract` for one client.
* [Executable self-copy](REFLECT.md) proves that a Rattle program can
  count branches and rebuild every fitting Words module, including itself.
  Run `make -C mir reflect-test` to rebuild it from returned memory, then
  use the copy on the six-function evaluator.
* [Native packed evaluator](PACKED_NATIVE.md) compiles all six recursive
  evaluator functions, the arena and a Linux entry point with RattleMini.
  Run `make -C mir packed-native-verify` to check the exact x86-64 file
  and prove that its normal exit reports the interpreted pair's left child.
* [Optimizer self-application](UNIFIED.md) proves that a shape optimizer
  written in Mixie optimizes its own implementation, reaches an exact
  syntax fixed point and preserves all programs. Run `make -C mir unified-test`
  for a four-call packed MIR example and DP schedule checks.
* [Verified native example](NATIVE.md) uses the self-optimized compiler
  path and Rattle's bootstrap backend. Run `make -C mir native-verify`
  to build a Linux x86-64 ELF and check that any normal exit has code 42
  under Rattle's launch and host assumptions.
* [Expression rewriting and profitability](REWRITE.md) specializes a
  rewriter on the facts returned by search. Run `make -C mir rewrite-test`
  to bootstrap the compiler, rewrite updates in packed MIR and check
  the schedule built with the loop recovered from memory.
* [Bounded fixed-point search](SEARCH.md) generates a Mixie program
  that compares successive vectors and retains the first stable depth.
  Run `make -C mir search-test` to check six single-invocation searches
  in packed MIR and the decisions made from their returned bytes.
* [Simultaneous abstract-state transfer](TRANSFER.md) compiles an
  entire plan's fact updates to a reusable Mixie program. Both DP
  frontends use it. Run `make -C mir transfer-test` to check two
  packed programs over three successive iterations each.
* [Self-applicable branch analysis](SELF_ANALYSIS.md) specializes the
  analyzer inside Mixie on its own code. Run `make -C mir analysis-test`
  to follow the returned decisions from Rattle machine executions into
  the DP optimizer's correctness and cost proofs.
* [All three Futamura projections from packed memory](PROJECTIONS.md)
  derives a compiler generator, a compiler and two executable programs.
  Run `make -C mir projections-test` to check the chain and see each
  program run on three inputs.
* [Self-application through Rattle’s MIR denotation](UPSTREAM.md)
  proves both directions for the six generated functions. Both kernels
  check the generator result from the initial bytes with
  `make -C mir refine-test`.
* [Packed evaluator refinement](REFINEMENT.md) connects the six MIR
  functions to tree semantics for every successful execution in the
  supported fragment.
* [Mixie running in MIR](BOOTSTRAP.md) runs the structural specializer
  on itself, derives a compiler and rebuilds all six evaluator functions.
  Both kernels check the returned images and exact MIR. Try
  `make -C mir bootstrap-test`.
* [Self-application for Words](STAGING.md) boots the structural specializer
  on its own code. The resulting compiler generates MIR for the full Words
  suite and the dynamic programming examples. Run `make -C mir stage-test`.
* [Recursive list programs](RECURRENCE.md) infer their state directly in
  Rattle. A verified abstract interpreter specializes startup and loop
  updates and proves the scan never evaluates more conditions. Try
  `make -C mir recurrence` from the repository root.
* [Verified dynamic programming](DP.md) checks all 55 recursive summaries
  selected by Mixie on the 220-program suite and emits native loops. Run
  `make dp-test` from the repository root.
* [Words native compiler](WORDS.md) specializes a 16-opcode interpreter,
  checks the exact residual MIR and builds x86-64 executables. Try
  `make -C mir words-bench` for seven benchmarks or `make -C mir mvp`
  to include the proof checker comparison.
* [Direct checker specialization](DIRECT.md) builds a complete AnTT
  checker with specialized versions of its existing Rust evaluator.
  The [typed MIR translation](TYPED.md) connects the compiler's
  exported operands and control flow to the [lockstep proof](LOCKSTEP.md)
  for recursive calls, shared memory effects and unwinding.
  Try `make -C mir direct` with rustc-dev installed.
* The [indexed vector example](VECTORS.md) checks a family
  with a type parameter and length index, normalizes blocked eliminations
  in MIR and specializes conversion of types that depend on them.
  Try `make -C mir vectors`.
* [Checking definitions and eliminators](GLOBALS.md) derives dependent
  types for packed globals, normalizes the inferred eliminator types in
  MIR and specializes the method checks of a dependent definition.
  Try `make -C mir globals`.
* [Kernel closures and inductive elimination](RUNTIME.md) resumes packed
  closures in MIR, unfolds global definitions and computes a type by
  recursion on a natural number. It specializes a conversion check.
  Try `make -C mir runtime`.
* [Packed terms and normalization](PACKED.md) translates a packed Rust
  heap snapshot with a proof for each reachable child, normalizes in
  recursive MIR, and specializes the resulting dependent check.
  Try `make -C mir packed`.
* [Dependent checking](DEPENDENT.md) derives typing certificates, lowers
  open applications to recursive MIR, and specializes an indexed family.
  Try `make -C mir dependent`.
* [Checker fragments over a term arena](ARENA.md) compares ordered record
  labels and specializes a recursive lambda checker with a mutable scope.
  Try `make -C mir arena`.
* [Recursive programs with memory and calls](RECURSION.md) covers whole
  function tables, stack and heap effects, loops and unbounded recursion.
  Its main theorem preserves Rattle machine behavior in both directions.
  Try `make -C mir recursive` from the repository root.
* [Self-application](#how-self-application-works) proves all three Futamura
  projections for a finite Boolean fragment. The specializer, compiler
  generator, generated compiler and final program all have MIR representations.

For instance, [one interpreter](src/Interpreter.antt) takes two inputs and
four opcode bits. Those bits say what to return on 00, 01, 10 and 11. Give
the specializer the opcode 0110 and it produces a two-argument XOR function.
The result contains only tests on locals 0 and 1 and literal returns.
[Another example](src/Examples.antt) starts with hand-written MIR that uses
a temporary and a binary XOR instruction. Fix the second argument to true
and the result is negation. The theorem `negation` checks the exact output
function, including its signature.

## Reproduce

Start with the [clean checkout guide](WORKFLOW.md) for the challenge suite,
worked example, failure diagnostics and evidence to record in Linear.

Use the [Rattle checkout](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56` next to the Mixie
checkout. The [project file](antt-project.json) mounts its semantics and
standard library directly. Start in the Mixie repository root, with
Rust, Make and Python 3 installed.

```sh
make -C mir tools    # build antt and antt-core if needed
make -C mir combined # run both passes through one MIR entry, on itself and Stairs
make -C mir bitcount # self-optimize, specialize two counters and prove their answers
make -C mir verify   # fresh cache, both kernels, then executable tests
make -C mir specialize    # import MIR and export with original local numbering
make -C mir stack-test    # rebuild the importer and optimize the analyzer
make -C mir execution-test # prove the importer and optimizer runs in both kernels
make -C mir specialize-verify SOURCE=mvp/abstract/recursive.mir BUDGET=3
make -C mir analyzer-native-verify  # include execution-test and certify the analyzer ELF
make -C mir abstract-test # check self-application, loops and rejected mutations
make -C mir abstract SOURCE=mvp/abstract/join.word BUDGET=3
make -C mir reflect-test  # rebuild the inspector and evaluator from returned words
make -C mir direct   # specialize the existing proved kernel (requires rustc-dev)
make -C mir demo     # print normalized MIR and example results
make -C mir recursive  # print the recursive residual and memory observations
make -C mir arena      # print checker results and specialized functions
make -C mir dependent  # check an indexed family against the Rust kernel
make -C mir packed     # normalize packed types and specialize the scope checker
make -C mir runtime    # resume closures and specialize type conversion
make -C mir globals    # infer eliminator types and specialize method checks
make -C mir vectors    # normalize open eliminations and specialize indexed checks
```

The check uses the native extensions `nat,char,string` required by the
upstream libraries. No extra axioms are enabled. Python runs the commands,
checks the printed examples and tests a deliberately false proof. The
proofs themselves are in AnTT. The native Rattle compiler bootstrap is
independent of this check.

## What is proved for the Boolean fragment

| Scope | Theorem | Guarantee |
| --- | --- | --- |
| Arbitrary MIR body | [`preserve`](src/Pass.antt) | Equal `run_body` trees under the same context, type list and locals satisfying the known Boolean facts. |
| Canonical MIR | [`specializes`](src/Emit.antt) | Applying the pass to the source yields exactly the decoded residual body. |
| First projection | [`first`](src/Projections.antt) | Specializing an interpreter at a program and dropping the static parameters preserves the full `run_function` tree for every dynamic input. |
| Second projection | [`second-mir`](src/Projections.antt) | Running the compiler obtained by specializing the specializer produces code that decodes to the same MIR as direct specialization. |
| Third projection | [`third`](src/Projections.antt) | Running the compiler generator on the interpreter produces exactly the second projection's compiler. |
| Execution of the specializer | [`implements`, `self-application`, `self-generator`](src/Self.antt) | Running the specializer's MIR implements the pass on canonical bodies, including when its argument encodes the specializer itself. |
| Complete pipeline | [`agreement`, `correct`](src/Projections.antt) | The generated compiler produces the same syntax as the direct pass and its output preserves the interpreter's execution tree. |
| Imported MIR function | [`Output`, `produce`, `identical`](src/Import.antt) | Every accepted function gets a residual and a proof for all dynamic arguments. A shortcut computes the same function without constructing higher-order tables. |

The raw pass examines the outermost statement. It selects a branch of
`seq (cond (copy j) left right) skip` if local `j` is the current known
bit. It repeats this operation for consecutive known bits, without
crossing intervening statements or changing the signature. Arbitrary
branch bodies may contain calls, faults or control transfers. Equality
of execution trees preserves those outcomes too.

## How self-application works

A [shape](src/Pass.antt) is one bit or a product of shapes. For fixed
static, dynamic and output shapes, a canonical MIR program tests every
static input bit, then every dynamic bit, then returns literals. The
branch structure is fixed, so the complete syntax can be encoded just
by the return bits. The [encoding](src/Tables.antt) stores one row per
dynamic input and one column per static input. Specialization extracts
a column. The layout in MIR puts dynamic parameters first so the pass
can remove all static parameters without renumbering the remaining ones.

`M` tabulates this operation into the same representation. Its static
input is program code and its dynamic input is the original static
argument. The output is a whole residual program. Multi-bit results use
[one MIR function per output bit](src/Run.antt). The proofs establish
pure returns for all output projections before reassembling the bits.
The function-level proofs use the upstream x86-64 layout test context
with an empty environment.

Self-application is **typed and indexed by shape**. Each level uses the
same definition at the larger input shape needed to hold the preceding
level's code. The general AnTT pass and the importer sit outside this
representation. Only the canonical specialization operation is itself
encoded in MIR.

[The demo](src/Demo.antt) evaluates the third projection and runs the
resulting compiler. Opcode 1 produces the two return bits `(true, false)`.
The generated function therefore returns false on true. The tests also
compare compiler bodies obtained by executing the specializer on itself,
by direct specialization and by running the generator. Two exhaustive
sweeps exercise all 16 one-static-bit, one-dynamic-bit programs on all
four inputs, through both self-application and the generated compiler.

## Bringing in other MIR

Construct a `RattleLanguage.Syntax.Function` as in [Examples](src/Examples.antt).
Pass the static shape, dynamic shape, function and static value to
`specialize-function`. Parameters must be supplied in dynamic-then-static
order. A successful result contains a function and its proof. The importer
checks **every** Boolean argument combination for an immediate Boolean
return. A fault or visible call on even an unselected input causes rejection.
Evaluation can also hit resource limits. For larger inputs, `check` followed
by `shortcut` avoids expanding the generator, as in the four-bit interpreter.

The representation is exponential. Even the smallest example has four
program bits, then 64 bits for the specializer. An explicit next-level
table would have 2^64 possible static inputs. The examples reduce only
the portions demanded by evaluation. The shortcut still pays the cost
of enumerating the original input domain.

The [whole-program pass](RECURSION.md) works directly on general MIR and
has a separate correctness theorem. The projection proofs above do not
establish self-application for that pass. The [structural generator](STAGING.md)
proves agreement with that pass for the images of the Words interpreter.
