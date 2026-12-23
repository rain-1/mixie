# Source self-application and the AnTT checker

The goal is a clean build where a specializer written in
ordinary Rattle generates a compiler generator, produces a usable checker
specialization, and checks its own build evidence faster. Two unmodified
kernels must be able to validate the evidence independently. Speed is a
hypothesis until measured. Keep a working stock path at every milestone.

See the [first seven waves and reproduction commands](sol/bootstrap/README.md).

## What already works

* The [specialization proof](sol/bootstrap/producer7/README.md) relates
  successful runs of the pinned lowered producer to B1 execution and the
  second and third projections. Both kernels check the trace induction.
  The connection to the production loops also uses Z3 and a written proof.

* The [Words optimizer](sol/expanded/README.md) consumes its own 7,018-word
  image and reaches a byte fixed point on the reported run. Its small-client
  path still takes a host-supplied recipe bank.
* The [packed chain](sol/projection-chain/README.md) derives four calls
  through MIR. The [production slice bridge](sol/challenges/slices/README.md)
  admits specific reviewed functions. Neither establishes that the complete
  source of a new `.rt` specializer lies in its own supported language.
* The [direct checker experiment](DIRECT.md) already builds a specialized
  proved kernel. Its Rust driver supplies the transformation. Reuse its
  typed graph, proof obligations and differential tests as controls.
* [Narrowing imports](sol/next/profile/README.md) reduced one replay from
  3,654 to 1,513 items while the target stayed at 322 kernel steps. Count a
  reduction in input work separately from a faster kernel on identical work.

## The bootstrap contract

Write `S(p, a)` for specialization of program `p` on static argument `a`,
with dynamic data left for later. The same image format must represent S,
interpreters, clients and generated code. Pass budgets and arena ownership
explicitly. Under the declared domain and resource conditions, executing
the residual on x must agree with p(a, x), including observable writes and
typed refusals. An incomplete specialization cannot authorize installation.

| Artifact | Construction | What stays dynamic |
| --- | --- | --- |
| Policy-specialized optimizer | Fix a policy in the compiled specializer | Client program, static facts and runtime data |
| Residual client | `S(I, P)` | Input x |
| Compiler for interpreter I | `S(S, I)` | Program P, then x |
| Compiler generator | `S(S, S)` | Interpreter I, then P, then x |

The decisive test is to freeze the generator **before** selecting a second
interpreter, then freeze each generated compiler before selecting its
clients. Feed the actual returned bytes into the next stage. The host can
serialize, invoke, link and independently check results. It cannot provide
a preselected branch map, schedule, recipe bank or replacement function.
A stable optimizer image alone does not demonstrate the last two rows.

## First eight Sol assignments

Start the following in parallel. Each owner should deliver a runnable
fixture, an adverse case and a short statement of the remaining assumptions.
The coordinator owns shared interfaces and integration. Until the ABI lands,
use mock inputs and label them as such.

| Issue | Owner's first deliverable |
| --- | --- |
| [RIV-91](https://linear.app/river000/issue/RIV-91/inventory-the-rt-operations-mixie-needs-to-import) | A compiler coverage report for a small representative Rattle entry |
| [RIV-92](https://linear.app/river000/issue/RIV-92/recover-a-linked-function-table-from-compiler-output) | A linked function importer with a missing-callee rejection test |
| [RIV-93](https://linear.app/river000/issue/RIV-93/implement-a-checked-slice-and-output-buffer-abi) | A borrowed input and mutable output ABI with overlap and exhaustion tests |
| [RIV-94](https://linear.app/river000/issue/RIV-94/freeze-the-specializer-calling-convention-and-executable-semantics) | An executable contract and fixtures for S, including static program values |
| [RIV-95](https://linear.app/river000/issue/RIV-95/freeze-a-representative-proof-corpus-and-an-untouched-holdout) | A checker corpus with valid and invalid twins and a sealed holdout |
| [RIV-96](https://linear.app/river000/issue/RIV-96/measure-verifier-phases-kernel-work-and-memory-separately) | A benchmark harness and a stock versus stock noise measurement |
| [RIV-97](https://linear.app/river000/issue/RIV-97/shrink-the-optimizer-proof-closure-without-changing-claims) | A reduced dependency closure for one full optimizer certificate |
| [RIV-104](https://linear.app/river000/issue/RIV-104/derive-the-first-projection-on-an-effectful-interpreter) | An effectful interpreter, reference executions and held-out programs. Complete the first projection once S is available |

**First integration gate.** Agree on a program format and resource contract,
compile a small Rattle interpreter, import its entire reachable table,
and compare execution on a dynamic branch and a failed write. In parallel,
produce a phase-by-phase profile of an unchanged checker. If the importer
cannot represent a construct used by S, change S or implement that construct
before expanding the client suite.

## Workstreams and dependencies

A and B converge at the first self-run. D proceeds independently. Use the
existing direct specialization as a comparative baseline while C is built.
The linked experiment E depends on both C and D. Start collecting evidence
for F from the first artifact, even though its final replay depends on E.

### A. Close production Rattle over the specializer’s own source · [RIV-85](https://linear.app/river000/issue/RIV-85/close-production-rattle-over-the-specializers-own-source)

Compile the ordinary `.rt` implementation of Mixie and import every reachable operation from its entry. Require a second, unseen client. No per-program digest dispatch, recipe bank or handwritten substitute for a reachable function. Start from `mir/sol/challenges/slices` and `mir/STACK.md`.

* **A1 · [RIV-91](https://linear.app/river000/issue/RIV-91/inventory-the-rt-operations-mixie-needs-to-import) — Inventory the .rt operations Mixie needs to import.** Compile a thin .rt entry with slice reads, output writes, a tagged instruction, helper calls and a loop. Walk the production entry’s reachable functions, including core helpers. Emit a versioned coverage report with source locations and one minimized fixture per unsupported operation. Re-run on S as its modules land.

* **A2 · [RIV-92](https://linear.app/river000/issue/RIV-92/recover-a-linked-function-table-from-compiler-output) — Recover a linked function table from compiler output.** Build a general importer for production functions, type layouts, call targets and core dependencies. Preserve source locations. Round-trip a multi-crate example and reject missing, ambiguous or swapped callees. Use the existing Frog gap helper as a regression. No exact-body allowlist.

* **A3 · [RIV-93](https://linear.app/river000/issue/RIV-93/implement-a-checked-slice-and-output-buffer-abi) — Implement a checked slice and output-buffer ABI.** Specify length, width, aliasing, mutable versus borrowed spans, failure codes and capacity. Prove address bounds and preservation outside the output. Test overlapping spans, empty input, one-word-short output, word overflow and a wide Frog result.

* **A4 · [RIV-101](https://linear.app/river000/issue/RIV-101/demonstrate-frontend-closure-on-the-entire-source-specializer) — Demonstrate frontend closure on the entire source specializer.** Use A1 to drive missing lowerings for control, calls and checked operations. Compare the imported program with production execution including refusal. Require complete reachable coverage of B and an unseen source program with changed identifiers and layouts. Produce a machine-readable list of any surviving assumptions. Depends on A1, A2, A3, B4.

### B. Implement a binding-time specializer in verified Rattle source · [RIV-86](https://linear.app/river000/issue/RIV-86/implement-a-binding-time-specializer-in-verified-rattle-source)

Ship `S(program, static inputs, budget)` as an ordinary `.rt` library. S must produce a reusable residual on dynamic inputs. Prove the supported semantics, bound expansion and distinguish preserved dynamic operations from refusal. Use `mir/STAGING.md` and `mir/ABSTRACT.md` as references.

* **B1 · [RIV-94](https://linear.app/river000/issue/RIV-94/freeze-the-specializer-calling-convention-and-executable-semantics) — Freeze the specializer calling convention and executable semantics.** Define typed program images, static arguments, dynamic inputs, effects, refusal and budgets. Include static program values so S can consume S. Publish golden fixtures shared with A and a reference evaluator for terminating, refusing and bounded-out executions.

* **B2 · [RIV-98](https://linear.app/river000/issue/RIV-98/write-the-binding-time-analysis-in-ordinary-rt) — Write the binding-time analysis in ordinary `.rt`.** Implement a worklist for constants, unknown values, joins, back edges and call summaries. Prove facts conservative with respect to B1. Test a mode forwarded through recursion, a partially known loop, and invalidation by an aliased store. Depends on B1.

* **B3 · [RIV-99](https://linear.app/river000/issue/RIV-99/emit-reusable-residual-programs-and-memoize-recursive-variants) — Emit reusable residual programs and memoize recursive variants.** Implement .rt emission with checked cursors, reserved function IDs, memoized specialization keys and bounded generalization. Keep unknown control dynamic. Demonstrate recursive reuse, two static environments for one callee, budget fallback and clean rejection on output exhaustion. Depends on B1.

* **B4 · [RIV-100](https://linear.app/river000/issue/RIV-100/prove-and-run-the-first-source-level-specialization) — Prove and run the first source-level specialization.** Link B2 and B3 behind one .rt entry. Connect each accepted residual to source behavior under the static facts, including memory and refusal. Replay a nontrivial client and mutated certificates in both stock kernels. Demonstrate removal of a static dispatch while preserving a dynamic branch. Depends on B2, B3.

### C. Self-apply source Mixie and derive a compiler and compiler generator · [RIV-87](https://linear.app/river000/issue/RIV-87/self-apply-source-mixie-and-derive-a-compiler-and-compiler-generator)

Use only the compiled `.rt` specializer to produce the subsequent stages. Distinguish optimizing S itself from specializing S with its program argument known. Require an unseen interpreter and programs selected after generation. Extend the evidence in `mir/sol/projection-chain`.

* **C1 · [RIV-103](https://linear.app/river000/issue/RIV-103/optimize-the-compiled-rt-specializer-and-run-the-returned-bytes) — Optimize the compiled `.rt` specializer and run the returned bytes.** Build S0 with production Rattle. Have S0 specialize itself for a fixed policy with program and facts dynamic. Decode and execute S1 directly from returned bytes. Compare S0, S1 and S2 on unseen clients. Report byte stability separately from semantic agreement. Reject stale cursors or substituted residuals.

* **C2 · [RIV-104](https://linear.app/river000/issue/RIV-104/derive-the-first-projection-on-an-effectful-interpreter) — Derive the first projection on an effectful interpreter.** Supply a bytecode interpreter I and specialize it for program P to get a residual accepting only dynamic input. Check returned values, writes and refusal against I(P,x) on unseen programs. Prove static opcode dispatch disappears at selected sites and retain input-dependent control.

* **C3 · [RIV-106](https://linear.app/river000/issue/RIV-106/generate-a-compiler-by-specializing-s-with-an-interpreter) — Generate a compiler by specializing S with an interpreter.** Compute compiler_I = S(S,I) with P dynamic. Run it on two programs chosen after compiler creation. Compare compiled behavior with the first projection and I, check artifact provenance, and show that the host neither computes static facts nor constructs target bodies. Depends on C1, C2.

* **C4 · [RIV-108](https://linear.app/river000/issue/RIV-108/generate-compilers-for-two-interpreters-from-one-self-application) — Generate compilers for two interpreters from one self-application.** Compute cogen = S(S,S) before choosing either interpreter. Run cogen on I and a second interpreter with a different data model. Check both resulting compilers on held-out programs. Record the exact bytes between stages and prove the composition of successful calls under explicit bounds. Depends on C3.

### D. Identify where AnTT verification actually spends time · [RIV-88](https://linear.app/river000/issue/RIV-88/identify-where-antt-verification-actually-spends-time)

Build the reproducible baseline for optimizing proof verification. Separate dependency closure, elaboration, loading and kernel execution. Rank measured hot paths and bound the payoff of each. Start with `mir/sol/next/profile` and `mir/DIRECT.md`.

* **D1 · [RIV-95](https://linear.app/river000/issue/RIV-95/freeze-a-representative-proof-corpus-and-an-untouched-holdout) — Freeze a representative proof corpus and an untouched holdout.** Build a versioned manifest covering the direct checker suite, source contracts, rolling proofs, full optimizer and self-application certificates. Pair valid proofs with type errors, malformed inputs and resource refusals. Keep a separate holdout. Record expected judgments from stock tools and exact commands.

* **D2 · [RIV-96](https://linear.app/river000/issue/RIV-96/measure-verifier-phases-kernel-work-and-memory-separately) — Measure verifier phases, kernel work and memory separately.** Build a runner with immutable inputs, cold and warm caches, alternating run order, fixed worker counts and raw samples. Separate elaboration, dependency loading, decoding and kernel replay. Record steps, allocations where available, peak RSS and wall time. Report variation and an A/A noise floor.

* **D3 · [RIV-97](https://linear.app/river000/issue/RIV-97/shrink-the-optimizer-proof-closure-without-changing-claims) — Shrink the optimizer proof closure without changing claims.** Extend mir/sol/next/profile beyond the literal example. Compute a minimal dependency manifest for a full optimizer certificate and compare with its original closure. Recheck all referenced declarations, target hashes and axiom dependencies in both kernels. Measure cold and warm effects independently.

* **D4 · [RIV-102](https://linear.app/river000/issue/RIV-102/rank-live-kernel-specialization-opportunities-by-measured-payoff) — Rank live kernel specialization opportunities by measured payoff.** Instrument a disposable proved-kernel build. Measure normalization, conversion, environment lookup, literal checking and recursive reduction modes. Count dynamic call frequencies and stable arguments. Estimate end-to-end ceilings, cost of extra variants and select the first target. Report a no-go if benefits are below noise. Depends on D1, D2.

### E. Drive a real AnTT verifier specialization with the self-applied tool · [RIV-89](https://linear.app/river000/issue/RIV-89/drive-a-real-antt-verifier-specialization-with-the-self-applied-tool)

Replace one host specialization decision path with output from the generated specializer. Start with the existing recursive reduction-mode experiment. Link an isolated checker, prove the allowed edits and measure the outcome on held-out proofs. Preserve a stock fallback and report regressions.

* **E1 · [RIV-105](https://linear.app/river000/issue/RIV-105/export-a-typed-verifier-call-graph-consumable-by-source-mixie) — Export a typed verifier call graph consumable by source Mixie.** Use mir/direct/audit.rs and mir/TYPED.md to encode one hot recursive component from D4. Preserve identities, effects, argument positions, cleanup and unwind paths. Round-trip to the original graph and reject unsupported edits. Use the existing reduction-mode path as a control.

* **E2 · [RIV-107](https://linear.app/river000/issue/RIV-107/derive-checker-variants-through-the-generated-specializer) — Derive checker variants through the generated specializer.** Feed E1 through the generated tool from C. Keep proofs, environments and declarations dynamic. Derive calls and branch choices from emitted output. Compare the direct-mode control with mir/direct/validate.py and reject any policy that prescribes the answer. Preserve a bounded generic path. Depends on E1.

* **E3 · [RIV-109](https://linear.app/river000/issue/RIV-109/prove-the-generated-verifier-edits-across-recursive-calls) — Prove the generated verifier edits across recursive calls.** Adapt the typed and lockstep proofs to the generated graph. Check local simplifications, recursive edge mapping, mode transfer and unchanged refusal, cleanup and stack checks. Replay the certificate with stock kernels. Mutations of an edge, an operand or a refusal must fail. Depends on E2.

* **E4 · [RIV-110](https://linear.app/river000/issue/RIV-110/benchmark-a-linked-checker-against-stock-and-direct-builds) — Benchmark a linked checker against stock and direct builds.** Link an isolated antt-core using E2 and prove the edited sites are reached. Run the full corpus and holdout against stock, direct, dependency-only and combined variants. Compare judgments, refusal categories, elapsed time, memory, code size and amortization. Retain the stock binary by default if the result is neutral or slower. Depends on E3, D3.

### F. Replay the bootstrap and checker results independently · [RIV-90](https://linear.app/river000/issue/RIV-90/replay-the-bootstrap-and-checker-results-independently)

Produce a clean-room reproduction of the source bootstrap and verifier experiment. Stock tools must establish the evidence before an optimized checker is used. Bound resource failures and report the remaining trusted code. Extend `mir/sol/next/certificate` and `mir/sol/next/audit`.

* **F1 · [RIV-111](https://linear.app/river000/issue/RIV-111/bind-source-compiler-static-inputs-and-every-returned-artifact) — Bind source, compiler, static inputs and every returned artifact.** Extend the portable certificate bundle with versioned stage manifests including toolchain revisions, source digests, static arguments, limits and result ranges. Regenerate in a clean workspace and reject swaps of a compiler, checker, program image or stage cursor.

* **F2 · [RIV-112](https://linear.app/river000/issue/RIV-112/prove-failure-containment-and-sufficient-bootstrap-resources) — Prove failure containment and sufficient bootstrap resources.** Derive explicit bounds for the demonstrated bootstrap on frames, arena, emission and fuel. Track startup, progress and host IO assumptions separately. A short write, stale bytes, denied frame or exhausted budget must never authorize installing an incomplete result.

* **F3 · [RIV-113](https://linear.app/river000/issue/RIV-113/run-the-optimized-verifier-on-the-bootstraps-own-certificates) — Run the optimized verifier on the bootstrap’s own certificates.** Start from independently trusted stock tools. Replay S0 to cogen, the compiler outputs and the checker-edit proofs with stock kernels first. Then run the linked verifier on the same evidence and corrupted twins. Record any disagreements. Reject circular authorization and silent fallback. Depends on F1, F2.

* **F4 · [RIV-114](https://linear.app/river000/issue/RIV-114/publish-a-repeatable-bootstrap-and-checker-decision-report) — Publish a repeatable bootstrap and checker decision report.** Provide a single clean replay command with raw evidence, stage graph, timing distribution, break-even count, resource ceilings and remaining trusted components. Include the regeneration cost of the specialized tool. State which improvements merit promotion and which remain experiments. Depends on F3.

## Deciding whether to adopt a checker optimization

Keep two experiments distinct. First use the reduction-mode cycle as a
known test of whether Mixie can rediscover the direct driver's decisions.
Then choose a performance target from measured hot paths. If mode selection
accounts for too little time, keep it as a correctness control.

Compare stock, the existing direct build, reduced dependencies only,
Mixie-generated code on identical artifacts, and the combined configuration.
Run the same pinned inputs, alternate order and report cold and warm samples,
peak memory, code size and counts of accepted and rejected declarations.
For a fraction f of time in a hot path, even eliminating that path entirely
limits speedup to 1/(1−f). Budget the experiment accordingly.

Block promotion on any unexplained judgment or refusal difference. Require a
repeatable improvement beyond measured noise on the untouched holdout. Divide
extra build and verification cost by time saved per replay to report how
many replays recover the investment. If savings are nonpositive there is
no break-even point. A negative result is still a valid experiment.
