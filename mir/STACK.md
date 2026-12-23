# From a Rattle MIR table to a self-optimizing Linux executable

The [importer](mvp/import.word) reconstructs its own executable image from
MIR events. Its rebuilt copy imports the [optimizer](mvp/analyze.word).
The optimizer removes a branch from itself, then optimizes the importer.
A separate RattleMini build embeds the optimized analyzer in a Linux ELF
and runs it on its own code and a second program.

## Run it

Use the [pinned Rattle checkout](README.md#reproduce), AnTT tools, GCC,
Python 3.10+ and Linux x86-64. The native build uses Rattle's Bash and
GNU utilities and generates the backend mounts if absent. Run the
following commands from the Mixie root. A cold native build can take
several minutes and several GB of RAM.

```sh
make -C mir specialize SOURCE=mvp/abstract/relocated.mir BUDGET=3
cat out/stack/custom/client/optimized.mir

make -C mir verify abstract-test
make -C mir analyzer-native-verify
out/analyzer-native/mixie
echo "$?"  # 0 on this build
```

Use `make -C mir stack-test` to run just the importer, optimizer and
client certificate suite. Use `make -C mir execution-test` to include
the [recursive executions](EXECUTION.md) or replace `specialize` with
`specialize-verify` to check them on a custom client. The latter runs
after ordinary export, so check the command's status before relying
on the execution proofs.
`analyzer-native-test` stops after surface checking, byte comparison,
a mutation test and execution. `analyzer-native-verify` includes
`execution-test` and rechecks the generated native project with both kernels.
The generated projects live under `out/stack/<name>/src/Lib.antt` and
`out/analyzer-native/src/`.

The custom input is a **trusted AnTT expression** of type
`List RattleLanguage.Syntax.Function`. It uses the
[frontend ABI and instruction patterns](MIR_FRONT.md) with the local
layout extension below. It is separate from rustc's printed MIR.
Use paths relative to `mir/`. The custom command publishes the restored
MIR only after proof checking. It does not invoke the client's entry point.
The importer accepts up to 30,000 event words. The analyzer accepts
up to 16,000 encoded words and a trial budget from 0 to 16. It also
limits nested frames and total visits. A refusal fails the build.

## 1. Normalize and restore locals

The [example](mvp/abstract/relocated.mir) has ordinary word locals in
slots 3 and 4. Its Boolean and address temporaries live in 5 and 6.
Here is the effect of specialization in abbreviated MIR.

```text
input                                 installed
r3 = 7                                r3 = 7
r5 = (r3 == 7)                        r5 = (r3 == 7)
if r5 then r4 = wrapping_add(y, 1)    r4 = wrapping_add(y, 1)
      else r4 = 99
r6 = x & 255                          r6 = x & 255
store mem[r6], r4                     store mem[r6], r4
return r4                             return r4
```

The host test runs the canonical output on (263, 41), checks the return
value 42 and reads 42 at address 7. The kernel checks the exported
table with the **original** numbering for every invocation.

[MIRLayout](src/MIRLayout.antt) finds the first Boolean and first
indexed memory temporary, then permutes the local types and references.
It computes the inverse from the input even if a rewrite deletes the
memory operation. `inverse` proves that every index survives the two
permutations. For input F, canonical candidate G and budget n, installation
requires these equations.

```text
restore F (lower F)       = F
map (AI.pass n) (lower F) = G
map (AI.pass n) F         = restore F G
```

The third equation lets `correct` and `runs` reuse the verified pass
directly on F. This is translation validation for the combined
transformation. It makes no claim that arbitrary register renamings
preserve intermediate local maps. The final `exported` equality checks
the actual rendered table against the restored records.

## 2. Run the frontend on itself

[MIRWire](src/MIRWire.antt) serializes structured MIR in prefix order.
It emits separate events for assignments, operators, control, loads,
stores and calls. Admission by [MIRFront](src/MIRFront.antt) fixes the
types, memory places and ABI omitted from those events. The six-function
importer runs in the supported MIR subset via Words. It traverses nested
events, recognizes guards and masked memory, splits u64 constants and
writes a postfix image backwards into the high half of the arena.

| Input | Event words | Image words | Branches before → after |
|---|---:|---:|---:|
| Importer | 1,501 | 1,713 | 23 → 23 |
| Analyzer | 2,494 | 2,743 | 51 → 50 |
| Relocated client | 43 | 58 | 1 → 0 |
| Recursive client | 45 | 55 | 1 → 1 |
| [Straight-line client](mvp/abstract/linear.mir) | 36 | 49 | 0 → 0 |
| [Nested client](mvp/abstract/nested.word) | 62 | 89 | 3 → 3 |
| [Retry after a lost fact](mvp/abstract/retry.word) | 91 | 104 | 2 → 1 |
| [Early return](mvp/abstract/early.word) | 35 | 50 | 1 → 0 |
| [Mixed nested control](mvp/abstract/mixed.word) | 127 | 114 | 4 → 1 |
| All 16 handlers | 172 | 159 | 3 → 3 |

The [driver](mvp/stack.py) builds the second importer from its returned
words. It checks that this copy reproduces the same image, and that
the optimized importer still imports the analyzer exactly. Each
installation proves `sent` for the event list, `fed` for the recovered
words and `imported` for all reconstructed MIR records. The regression
suite corrupts each of the two streams and the exported table separately.

The seed parser, host process and GCC execution are outside the proof.
AnTT performs admission and serialization. [MIRPush](src/MIRPush.antt)
proves successful writes and full-buffer behavior for every valid cursor.
[Universal import](IMPORT_TOTAL.md) proves that all six functions together
successfully reconstruct every admitted table with at most 30,000 u64
event words and 32,768 image words. The [execution suite](EXECUTION.md)
transfers this result to the actual optimized importer. The stack tests
exercise both capacity boundaries and one-word overflows on all three
GCC implementations.

## 3. Prove the optimization and check its executable implementation

[MIRSearch](src/MIRSearch.antt) instantiates the [recursive MIR
traversal](src/AIAnalyze.antt) with the one-bit loop solver. Entry
inclusion holds initially and survives each join. A zero change bit
certifies back-edge inclusion. A nonzero bit retries with the joined
header. Zero remaining trials selects the original loop body. Each
choice builds a proof of the loop invariant and records its trace.

For every budget n and function table F, `MIRSearch.correct` proves
`Same F (optimize n F)`. The accompanying `states` theorem transports
finite machine executions between identical endpoints in both directions
under the Words link environment. The proof covers recursive calls and
shared memory. The traversal keeps unrecognized bodies unchanged.
No convergence or termination hypothesis is needed for program execution.

For every generated installation the kernels check exact agreement with
both this solver and the two-edge reference. On its own input the
analyzer made 11 trials, removed the profiling decision and reached a
checked MIR fixed point at budget 3.

The executable implementation also has direct proofs for these regions.

| Implementation | Universal execution guarantee under the stated bounds |
|---|---|
| [Frame operations](FRAMES.md), functions 3–5 | Clear, copy and join implement the abstract states and change bit. |
| [Emitter](src/MIREmit.antt), function 1 | Copy the exact interval backwards, update the cursor and preserve unrelated words. |
| [Balance](src/MIRBalance.antt) and [skip](src/MIRSkip.antt), function 2 | From one pending tree, consume exactly the encoded body including nested branches, loops, breaks and continuations. Return the lower boundary with memory unchanged. |
| [Operand step](src/MIRPrior.antt), function 6 | Move back by the encoded width of a local or immediate, leaving memory untouched. |
| [Abstract transfer](OPTIMIZER_TOTAL.md), functions 7–9 | Read operands, implement all 16 instruction transfers and evaluate control predicates on represented live frames. |
| [Linear traversal](src/TransferBlock.antt), functions 12 and 0 | Run each straight-line body and the entire table with at most four additional callers from entry. |
| [Dynamic branches](BRANCHES.md), functions 10, 12 and 0 | Run both arms from the same state, protect the first result through nested calls, join the answers and resume. Each nested level needs two additional callers. |
| [Known branches](CONTROL.md), function 10 | Keep the comparison, walk only the selected arm and return the correct cursor and continuation signal for eligible children. |
| [Loop trials](CONTROL.md), function 11 | For eligible bodies, derive each trial, retry on a changed header and restore the original body on exhaustion. Charge discarded walks against the visit quota. |
| [Complete traversal](MIXED.md), functions 12 and 0 | Run arbitrary mixtures of these cases within the frame and visit bounds. Recover the exact predicted stream from the returned bytes. |

The generated link equations check the actual routines and both suffixes.
[The recursive execution theorem](EXECUTION.md) covers any successful
derivation through the 13-function producer. For each installation the
kernels construct that derivation and check the returned bytes against
the pass. [MIRReuse](src/MIRReuse.antt) then transports returning
executions of each rebuilt producer in both directions for every later
input, preserving caller bounds and complete memory.
[TransferProgram.pipeline](src/TransferProgram.antt) derives success
and pass agreement for every fitting admitted straight-line client.
[ForkProgram.pipeline](src/ForkProgram.antt) extends this to nested
dynamic tests under [source and resource checks](BRANCHES.md).
[Generations](mvp/abstract/Generations.antt) gives the same guarantee
after any positive number of self-optimizations at budget 3. The [mixed
execution proof](MIXED.md) covers known tests and live loops for
the whole table. [LawPipeline.pipeline](src/LawPipeline.antt) proves
universal equality with the reference pass on parsed output. The
installer retains the strict input decoder and layout checks.
[FrameLimit](mvp/abstract/FrameLimit.antt)
proves that a 1,020-word admitted image can exceed the frame limit.

## 4. Compile the self-optimized analyzer

[The entry point](native/Analyzer.antt) appends function 13 to the
optimized table. A writable 65,536-word arena holds the work. A separate
read-only static holds exactly the returned analyzer image. The entry
checks the cursor and every output word after optimizing that image.
It then repeats the check for the canonical relocated client. Exit 1
signals a cursor or client mismatch and exit 2 a self-image mismatch.

[RattleMini](native/analyzer.py) compiled all 14 functions without
overflow stubs. The file had 12 pieces and 65,536 bytes. The build
compares every byte to the normalized proof term and checks that
flipping a bit in the first function invalidates its piece equality.
The Linux run returned 0.

* `Build.Checked.executable` certifies the exact file via upstream
  `IsCompiledFrom`.
* [AnalyzerRuns](native/AnalyzerRuns.antt) proves that replacing the
  original analyzer prefix with the optimized one preserves every
  invocation in the backend program, retaining the wrapper, foreign
  calls and statics. `replay` transports machine steps both ways.
* [AnalyzerTest](native/AnalyzerTest.antt) proves two direct calls in
  the backend program, retaining the first call's final memory outside
  the new client input. The calls use the canonical arena address. For the two certified
  returns, the readback theorems extract the words at each actual cursor
  and decode them to the rebuilt analyzer and the client residual.
  Every successful replay of either call from its stated initial memory
  returns the same value and memory. [AnalyzerSafety](native/AnalyzerSafety.antt)
  proves safety given a safe continuation at each certified return.
* [AnalyzerLoader](native/AnalyzerLoader.antt) proves that successful
  initialization places the self-image at block 0 and the arena at
  block 1 before the Linux input statics. The [loaded replay](sol/relocated-arena/README.md)
  starts from this memory, checks the bytes of both initializers,
  executes the store sequences and optimizer calls, and checks both
  output streams at their returned cursors.
* [AnalyzerEntry](native/AnalyzerEntry.antt) derives both static pointer
  lookups from the loaded memory. It reduces `WrapperReady` to safety
  of the rest of the actual entry body beginning at the supply loop,
  with the arena and self-image pointers installed in locals 0 and 4.
* [AnalyzerLaunch](native/AnalyzerLaunch.antt) uses the loader theorem
  for legal Linux inputs. Under its `WrapperReady` premise, a halted
  run returns zero or aborts on stack overflow. [AnalyzerExit](native/AnalyzerExit.antt)
  applies the executable theorem to show that any reachable normal exit
  has status zero under that premise and Rattle's launch, host and
  start conditions. [The rechecker](native/recheck.py) requires empty
  axiom lists for all 54 selected conclusions. Both kernels use the native
  natural, character and string extensions.

The last step of `analyzer-native-verify` [compares the published file](sol/native-optimizer/verify-image.py)
with the normalized `Build.Checked.image`. To repeat just that check, run
`python3 -B mir/sol/native-optimizer/verify-image.py` from the repository root.
Use `--binary PATH` for another file or `--project DIR` for another generated
project. By default the comparison assumes a trusted project and does
not execute the file. Add `--model /path/to/x86-run --seed 23` to run a
copy of the checked bytes in the [x86 model](sol/paths-native/README.md).
The full target also replays the proofs.

### From the loaded arena to the checked file

[Final.execution](sol/relocated-arena/loaded/src/Final.antt) constructs
a depth-25 path from the loaded memory after the static pointer lookups.
[SupplyRun](sol/relocated-arena/loaded/src/SupplyRun.antt) copies the
2,743-word self-image. [VerifyRun](sol/relocated-arena/loaded/src/VerifyRun.antt)
checks the first result against the immutable image.
[ClientRun](sol/relocated-arena/loaded/src/ClientRun.antt) overwrites the
input region with the 58-word client, calls the optimizer again and checks
the 48 returned words. The proof includes readback from word 65,488 in
the final arena and shows that no thread-local cleanup is pending.

[Final.ready](sol/relocated-arena/loaded/src/Final.antt) discharges
`WrapperReady` for every launch. The two optimizer calls each have
a budget of 24 additional callers. The wrapper accounts for one more.
`Final.runs_as` applies Rattle's executable refinement to the exact file.
`Final.normal_exit` proves that every reachable ordinary exit has status
zero given a valid launch, matching host and matching initial process.
Stack reservation can still fail. These results do not guarantee
termination or expose the source arena as a Linux output buffer.

[Explore the proof](https://rain-1.github.io/rattle-mixie/explorer/)
or [regenerate the page](explorer/README.md).

See the [follow-up investigations](sol/next/README.md) for a checked
MIR overflow example, physical stack estimates and client I/O prototypes.
