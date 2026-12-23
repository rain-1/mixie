# Rattle Mixie architecture and proof index

[Print the wall chart](architecture.pdf) · [Edit the vector diagram](architecture.svg) · [Full resolution PNG](architecture.png)

![Compiler architecture and proof boundaries](architecture.png)

Read the first row as one optimization run. Read A, B and C as separate experiments. B supplies the ordinary native build used in the feedback loop. C is the route we want to extend to the analyzer. The colors identify the evidence for each step. An amber step may run code whose MIR has a proof, while its native execution remains outside that proof.

## Language and compiler inventory

| Language or representation | What consumes it and what comes out |
|---|---|
| Scheme | The [original lab](../../README.md) specializes Scheme. Its [recursive-summary path](../DP.md) proposes suffix state for list programs. The DP checker verifies the proposed recurrence invariant for all 55 selected summaries in the 220-program suite. |
| Named recurrence equations | The [recurrence frontend](../RECURRENCE.md) infers state directly. Both DP paths use [simultaneous transfer](../TRANSFER.md), [bounded search](../SEARCH.md) and [profitable rewriting](../REWRITE.md) to produce Words loops. |
| Mixie first-order tree language | Programs and data share a representation. The [structural specializer](../STAGING.md) generates a compiler for Words. The [packed evaluator](../mvp/mixie.word) implements tree evaluation using six functions and arena handles. The [shape optimizer](../UNIFIED.md) can optimize its own code. |
| Words text, executable module and serialized u64 stream | [Python frontend](../mvp/frontend.py) parses text. [ReflectCodec](../src/ReflectCodec.antt) encodes the module. [ReflectCheck](../src/ReflectCheck.antt) decodes and checks it. [reflect.word](../mvp/reflect.word) copies it. [analyze.word](../mvp/analyze.word) optimizes it. The stream and the packed tree handles in A are different formats. |
| Rattle MIR | [Words](../src/Words.antt) defines the dispatching interpreter. [StageProgram](../src/StageProgram.antt) compiles static instruction tables to residual MIR. [AIProgram](../src/AIProgram.antt) supplies the reference optimization and installation check. |
| AnTT source and core terms | Mixie writes executable specifications and proofs in AnTT. Upstream AnTT elaborates them. [verify.py](../verify.py) invokes both core kernels with native natural, character and string extensions. AnTT is also the subject of the checker experiment below. |
| Python, C, GCC and x86-64 | Python orchestrates builds, emits certificates and [renders MIR as C](../mvp/backend.py). GCC compiles and links host executables or shared libraries. These tools sit outside the MIR theorem. Make runs the recipes. |
| RattleMini and Linux ELF | The upstream verified backend compiles supported MIR to x86-64. Mixie [connects the backend theorem](../native/Runs.antt) to specific executable bytes. [Arithmetic](../NATIVE.md) and [packed evaluation](../PACKED_NATIVE.md) have normal-exit results 42 and 11 respectively. |
| Rust and rustc typed MIR | A [separate Rust driver](../DIRECT.md) specializes the existing checker evaluator on its Boolean reduction mode and rebuilds antt-core. Rustc MIR and Rattle MIR have distinct semantics. |
| Rattle Rust dialect | The [earlier compiler-generator experiment](../../verified/README.md) includes a Rust-dialect producer. An independent checker validates supported x86-64 instruction blocks for increment and doubling in RAX. |

## Where the laws come from

**Upstream Rattle** supplies the [MIR language](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/logic/semantics), effect-tree semantics, byte memory operations, machine transitions, AnTT kernels and verified backend. These define what execution and proof checking mean. The backend theorem requires a source safety argument and relates modeled target executions to source behavior. Mixie discharges those obligations for the arithmetic and packed evaluator examples.

**Mixie** supplies these application-specific proofs. The names below point to the formal statements or their proof guides.

| Claim | Scope and evidence |
|---|---|
| Specialization preserves meaning | [Staging](../STAGING.md) proves agreement with the whole-program pass on supported tables. [Upstream refinement](../UPSTREAM.md) connects packed execution and tree evaluation. [Three projections](../PROJECTIONS.md) checks the generator, compiler, two programs and six outputs in succession. |
| A program can rebuild its own image | [Reflect.correct](../src/Reflect.antt) covers fitting, admitted modules. The copy decodes to the same module and preserves the source. |
| Optimization preserves observable behavior | [AIProgram.install](../src/AIProgram.antt) gives equivalent behavior for accepted stream pairs. [AIChain.replay](../src/AIChain.antt) transports finite machine executions both ways. [AILoop](../src/AILoop.antt) handles unbounded object-level loops. |
| Both incoming states imply the join | [AIState.left and right](../src/AIState.antt) prove both implications. X ≤ Y means every concrete local map satisfying X satisfies Y. A header H must cover both the entry and the back edge. |
| Physical state implements abstract facts | [FrameRep.valid](../src/FrameRep.antt) proves equivalence for represented states. [FrameOps.verified](../src/FrameOps.antt) proves the linked routines on initialized, in-bounds frames with disjoint source and destination. Stack refusal remains possible. |
| Repeating a merge with unchanged source returns zero | [FrameChecks.twice](../src/FrameChecks.antt) uses the first call's actual memory. A fresh loop iteration may change the source. |
| The Rust checker transformation preserves control and effects | [Typed translation](../TYPED.md) and [lockstep](../LOCKSTEP.md) cover the exported model under operand, alias and shared-effect assumptions. Extraction from rustc and native code generation remain trusted. |

**Update since the chart.** The [executable importer and analyzer](../STACK.md)
now bootstrap from MIR events and the optimized analyzer runs in a
certified ELF. The one-bit solver has a universal semantic proof.
The [recursive execution proofs](../EXECUTION.md) recover the installed
program from both producers' actual memory for certified runs.
[Universal import](../IMPORT_TOTAL.md) proves successful reconstruction
for every fitting admitted input, even with the optimized importer.
[Optimizer execution](../OPTIMIZER_TOTAL.md) covers every instruction
transfer and complete straight-line clients. [Recursive branches](../BRANCHES.md)
extends this to nested dynamic tests and proves stability across
optimizer generations. The chart predates the sibling frame fix.
The current self-test has 2,743 input words and 2,715 output words
with metrics disabled. [Known tests and live loops](../CONTROL.md)
have entry proofs for eligible children. [Whole-table execution](../MIXED.md)
now covers mixed nesting under the resource checks. Universal pass
agreement for mixed inputs and native launch safety remain open.
[AnalyzerRuns](../native/AnalyzerRuns.antt) transfers safety from
the original analyzer with the same Linux wrapper.

Regenerate the diagram with `python3 mir/architecture/draw.py` from the repository root using Inkscape.
