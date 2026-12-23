# Executing Mixie's recursive producers in the proof

The [bootstrap](STACK.md) generates two recursive Rattle MIR tables. The
importer has six functions and the optimizer has thirteen. An input and
a proposed output alone establish no connection to either execution.
[The proof driver](mvp/execution.py) derives the importer's execution
from [admission and capacity alone](IMPORT_TOTAL.md) and checks the
optimizer's execution from the input arena to the returned cursor.

## Reproduce

Use the [pinned Rattle tools](README.md#reproduce) and the Linux
prerequisites in [STACK.md](STACK.md). Run from the repository root.

```sh
make -C mir verify
make -C mir execution-test
make -C mir specialize-verify SOURCE=mvp/abstract/linear.mir BUDGET=16
make -C mir specialize-verify SOURCE=mvp/abstract/recursive.mir BUDGET=3
make -C mir analyzer-native-verify
```

The last target includes the execution suite. The other commands
can be run separately. The custom target performs the ordinary
specialization first, then checks the producer executions. Only a
successful second check certifies those executions. Clients with
packed control flow can exceed the optimizer's proof search bounds
even when ordinary specialization succeeds.

For the generated proofs, open `out/stack/execution/src/` or
`out/stack/custom/execution/src/`. The rechecker uses a fresh cache,
runs both AnTT kernels and checks the dependency lists of named
conclusions. It enables the natural, character and string extensions.

## Two ways to establish execution

[ImportTotal.import-all](src/ImportTotal.antt) constructs a path for the
importer by induction on the admitted program. Its caller allowance is
twice the event length plus five. Each generated `structural` theorem
starts from the MIR table and its admission facts. The standard
fixtures retain independent bounded replays of import.

For straight-line clients, [TransferProgram.pipeline](src/TransferProgram.antt)
also constructs the optimizer execution by induction. The driver
proposes a witness that every body consists of operations and an end.
AnTT checks that witness against the source. This path needs four
additional optimizer callers and no search for the client. For nested
dynamic tests the driver proposes a source and resource check for
[ForkProgram.pipeline](src/ForkProgram.antt). Each nested arm adds two
callers. [The proof guide](BRANCHES.md) explains the exact conditions.
For known tests, loops and arbitrary mixtures of the two, the driver
uses [MixProgram.derived](src/MixProgram.antt). This theorem also
constructs the first self-optimization and its fixed-point repeat.
[The proof guide](MIXED.md) describes the source checks and variable
output invariant. Unusually deep custom inputs outside all structural
checks can still use bounded proof-producing search.

### Proof-producing search

[MIRExec.run](src/MIRExec.antt) is a proof-producing evaluator. It takes
the actual function table F, evidence for the function prologues, a
derivation height bound, a bound d on additional callers, an initialized
arena m, a function ID and two u64 arguments. Its success result carries
a proof of the complete final arena and return value.

For any such inputs, [MIRWitness.machine](src/MIRWitness.antt) turns
success into [FrameOps.Checked](src/FrameOps.antt). This provides three
independent conclusions.

1. A Rattle machine path reaches the returned value and memory, using
   at most d + 1 callers including the initial continuation.
2. Every reachable single-thread state satisfies the corresponding
   [safety invariant](src/ReflectFlow.antt). The machine may still deny
   a stack reservation.
3. Every finite [replay](src/Replay.antt) of the invocation that returns
   agrees on the value and complete final byte memory.

The proof is structural in the evaluation bound. The executable part
selects a path and [FrameRules](src/FrameRules.antt) supplies the
upstream semantic rule at each step. The [continuation stack](src/MIRTrial.antt)
distinguishes function return, branch continuation and loop back edge.
[Call dispatch](src/MIRDispatch.antt) enters the callee with the same
arena, reduces the caller allowance and resumes the caller with the
callee's final memory and returned word. A store changes the next
instruction's arena through a proved byte update.

Supported operations include word moves, checked Rattle binary
operations, Boolean branches on local 3, structured loops and exits,
indexed loads and stores through pointer 0, direct calls and returns.
Unsupported syntax, missing callees, invalid accesses, failed checks and
exhausted proof bounds yield refusal. The default search uses height
24,000 and 24 additional callers. These are proof search settings, separate from
the optimizer's loop trial budget.

## What connects the two executions

For bounded search, the checker compares every output cell. The
structural proofs establish the output suffix by induction on the writes.
Both prove the corresponding read on Rattle memory. If v is the return
word and z the final block, the observation is

```text
extract(v, z) = read(65536 - v, z.contents, v)
```

[MIRProducer.read](src/MIRProducer.antt) proves this observation for
**every** returning replay. `unique` uses that result to prove that
different execution bounds cannot certify different streams for the
same call and starting memory.

The `Pipeline` certificate contains both machine executions, the input
byte reads and an implication about arbitrary returning replays of each.
The importer starts at word 0. The optimizer starts at word 1 in a fresh
arena containing exactly the recovered stream. Given the existing
admission and pass-agreement proofs, the decoded importer output equals
the canonical input table, and the decoded optimizer output preserves
all outcomes and finite machine executions in both directions.
[MIRInstalled](src/MIRInstalled.antt) restores local numbers on the
actual decoded result and proves equality with the installation checked
by the export step.

| Generated module | What the kernels execute or check |
|---|---|
| Bootstrap | The seed and rebuilt tables equal the full table used by the structural proof. Both reproduce the same 1,713 words. |
| RunAnalyzer | The copy imports the original analyzer. That analyzer transforms its own 2,743 words. |
| RunImporter | The copy imports its own table and the rebuilt analyzer optimizes it. `generated` transfers successful import to that returned table for all fitting admitted inputs. |
| Repeat | The optimized importer still recovers the analyzer's exact input image. |
| RunClient, RunRecursive, RunOperators | Both producers run on the relocated client, recursive client and 16-handler fixture. Each proof includes the restored output. |
| Fallback | With zero loop trials the optimizer returns the complete original operator fixture, including its loop. |
| RunStraight | A two-function MIR client with a call and a store must use the structural proof through installation. |
| TransferSites | Both optimizer tables implement all instruction and predicate contracts. A chain checks wrapping, comparison, loss of facts and return in the actual frame. |
| Linear | Both entry points satisfy the [straight-line theorem](OPTIMIZER_TOTAL.md). A two-function instance also succeeds by independent replay. |
| Forks | The split body in both tables satisfies the [recursive branch theorem](BRANCHES.md). |
| RunNested, RunRecursive | The nested join regression and recursive client use the structural theorem through installation. |
| Control | The two linked implementations of function 11 match the retry proof, including the profiling rewrite. |
| RunEarly, RunRetry | A folded return skips a store. A loop loses a fact on retry and keeps exactly one of two tests. Both proofs reach installation. |
| Rollback | Budget 1 restores the exact original loop. Budget 2 takes two trials with no fallback and rejects that original image. |
| RunMixedClient, MixedChecks | Both dynamic arms shrink. The kernels check the nested loops, a folded break, visit charges, insufficient depth, independent replay and installation at every positive generation. |
| Generations | Structural execution reaches the same table and packed words at every positive generation. Each inherits the mixed execution theorem. |
| FrameLimit | The structural proof covers 125 levels with 254 additional callers. At 126 the optimizer returns zero despite fitting both input buffers. |
| Deep | A 14-level conditional succeeds structurally and by replay with 40 additional callers. Search with 24 refuses. |
| Negative | Zero caller allowance, insufficient height and a corrupted expected result cannot certify the proposed outputs. |

Two direct routine proofs complement replay. [MIRPush](src/MIRPush.antt)
proves both success and full-buffer behavior for the importer writer.
For a cursor in (32768, 65536] it changes only the cursor and new cell.
At or below 32768 it sets the error cell and returns zero.
[MIRPrior](src/MIRPrior.antt) proves that the optimizer backs up exactly
two words for an encoded local and three for an immediate, preserving
memory. The generated tables check the corresponding entries by equality.

## Reusing the generated producers on arbitrary inputs

The proofs for `RunAnalyzer` and `RunImporter` each yield a second
universal result. Let F be the original producer and G the table decoded
from a returning optimizer replay. For **every** later invocation i,
initial memory m, value v, final memory z and caller allowance d,
[MIRReuse.generated](src/MIRReuse.antt) proves both equivalences.

```text
Replay(F, m, enter(F, i), v, z)     ↔ Replay(G, m, enter(G, i), v, z)
Budget(F, d, m, enter(F, i), v, z)  ↔ Budget(G, d, m, enter(G, i), v, z)
```

The proof uses equality of the entry trees at every invocation. It
transports each recursive child and its continuation with the same
intermediate memory. No height limit or new execution check is needed
for this transfer. Given an execution certificate on F, `machine`
constructs a path on G within the same caller bound. On every returning
replay of G, `only` recovers the original result and the entire original
final memory, including scratch cells. The equivalences also hold when
neither version returns.

## What this means for native verification

[MIRTwice](src/MIRTwice.antt) verifies two calls sharing one arena.
The second input overwrites only its own span in the first result.
The second call sees the actual stale frames, counters and output.
[AnalyzerTest](native/AnalyzerTest.antt) checks this for the self-image
and the client compiled into the ELF.

[MIRLink](src/MIRLink.antt) proves that successful recursive paths
survive extending the function table while preserving its declarations
and existing definitions. A call to an absent function in the closed
table would fault, so no successful path can depend on one. The native
project instantiates this proof for the backend program with its real
wrapper and statics. The two paths are still at the canonical arena
address and start directly at function 0. With the wrapper present,
`AnalyzerTest.optimized` transfers an original bounded path to the
optimized program, and `AnalyzerTest.original` maps each returning replay
back. These two transfer lemmas allow arbitrary starting memory.

**Proof boundary.** Successful import follows for every fitting admitted
table. The [complete optimizer](MIXED.md) has successful execution and
exact output for every admitted input meeting the frame, caller,
size and visit checks. [LawPipeline.pipeline](src/LawPipeline.antt)
proves universal agreement for the parsed result, including after
self-optimization. The generated installer additionally checks strict
re-admission and local layout. [An example](src/LawExample.antt)
shows why re-admission requires its own check.
The next native proof must transport the paths to the loaded arena and account for the wrapper's initialization,
comparisons and exits. [AnalyzerRuns](native/AnalyzerRuns.antt) still
requires source launch safety. An observed Linux status of zero is a
test, separate from that obligation.
