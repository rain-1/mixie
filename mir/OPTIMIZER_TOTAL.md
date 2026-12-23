# Successful execution of the MIR optimizer

Two results now connect the [13-function optimizer](mvp/analyze.word)
to the [reference analysis](src/AIAnalyze.antt) from input conditions
alone. Both apply to the original MIR table and the table obtained by
optimizing the optimizer.

* **Every admitted image that fits the input buffer.** Each instruction
  has a successful abstract-state transfer, including instructions
  inside branches and loops. Each control predicate has a successful
  comparison. These are local contracts for a represented live frame.
* **Every such image with straight-line bodies.** Starting at function
  zero, the optimizer returns the exact stream predicted by the pass.
  Combining this with [universal import](IMPORT_TOTAL.md) gives both
  executions from an admitted MIR table. No client-specific search,
  proposed output or evidence of prior success is required.

[Recursive branches](BRANCHES.md) extends the second theorem to nested
dynamic tests and every positive self-optimization generation at budget 3.

The [mixed execution theorem](MIXED.md) derives the full run and its
output for every fitting admitted table, including combinations of
known tests, dynamic tests, loops and breaks. The more general theorem
uses a packed planner. [LawProgram.agrees](src/LawProgram.antt)
proves that the planner's words reconstruct the reference pass's
exact MIR for every such input.

An admitted image of just **1,020 words**
makes the current optimizer return zero. The [counterexample](#where-size-stops-being-enough)
also checks that the image and the source event stream fit their buffers.

## The whole-program theorem

[TransferProgram.pipeline](src/TransferProgram.antt) has the following
shape, with the two instantiations in [Linear](mvp/abstract/Linear.antt).

```text
p       canonical Rattle MIR function table
h       MIRFront.Admitted p xs
shape   TransferMain.Linear h.program
sizes   length (MIRWire.encode p) ≤ 30000, length xs ≤ 16000
words   both streams contain only u64 values
budget  0 ≤ b ≤ 16

⇒ MIRProducer.Pipeline Seed.table optimizer p (Import.depth p) 4 b xs xs
```

[Linear](src/TransferLinear.antt) permits every packed operation and
`end`. It excludes the packed `branch`, `while` and `leave` constructors.
A table can have many functions, recursive calls, loads, stores,
comparisons and guarded remainder. The latter expands into a conditional
in Rattle MIR but occupies a single packed operation. The analyzer visits
a client call as data and forgets its result. The client itself can diverge.

The two occurrences of `xs` are intentional. Today's pass uses facts to
simplify control flow and retains operations. [TransferIdentity.table](src/TransferIdentity.antt)
proves that the pass keeps these tables for any loop solver and budget.
Separately, [TransferProgram.optimize](src/TransferProgram.antt) proves
that the executable returns cursor `65536 - length xs` and the exact
input words at that cursor. This standalone theorem needs only the
packed input conditions. The event bound enters when composing with import.

[Pipeline](src/MIRProducer.antt) includes input reads and successful
Rattle paths for both producers in their respective arenas. For arbitrary
returning replays, decoding the importer gives the original table.
Decoding the optimizer preserves outcomes and finite machine executions
between the same endpoints in both directions. Each
[Checked](src/FrameOps.antt) execution also gives an invariant on all
reachable single-thread states and uniqueness of the return word and
entire final memory. The optimizer needs four additional callers, five
including the initial continuation. Rattle may still deny a stack
reservation. This is a MIR theorem at the canonical arena address.

## From admission to a single instruction

1. [TransferAdmission.admitted](src/TransferAdmission.antt) derives
   opcode bounds, allowed destinations, readable operands and comparison
   forms from the existing validity check. It recurses into both arms,
   loop bodies and continuations. [TransferImage.initial](src/TransferImage.antt)
   runs the actual clear routine and locates every instruction and test
   in that resulting arena. `prepare` also works with stale frame and
   output contents. `after` and `reuse` carry input spans through writes.
2. [TransferSites](mvp/abstract/TransferSites.antt) checks the complete
   MIR definitions of functions 6–9 against [TransferCode](src/TransferCode.antt)
   in both generated tables. [TransferArg](src/TransferArg.antt) handles
   two-word local references and three-word immediates, including the
   reconstruction of a u64 from two halves. An unknown operand clears
   the validity bit at 16386. A known second operand cannot undo that.
3. [TransferTotal.transfer](src/TransferTotal.antt) takes a real span
   `(j, i]` with `i ≤ 16000` and a [represented frame](FRAMES.md) at a
   base in `[16400, 32512]`. The frame must be live, with no known fact
   for the address scratch local 4. Function 8 returns the opcode
   position `j + 1 < i` with two additional callers. The new frame
   represents [step](src/TransferSpec.antt). All words outside the
   128-word frame and scratch word 16386 are unchanged.
4. [TransferReference.agrees](src/TransferReference.antt) proves that
   running the reference traversal on the emitted operation yields
   exactly this normal successor for any solver and budget. It
   distinguishes failure to build a plan from a successful return with
   no normal edge. The scratch invariant starts true and survives
   transfers and joins. It is needed because memory operations generate
   an address mask in local 4.

| Packed opcodes | Abstract effect |
|---|---|
| 0, 1, 3 | Move a known value or compute wrapping addition or multiplication from known inputs. Otherwise forget the destination. |
| 2, 5–7 | Forget the result of subtraction, bitwise operations and shift. |
| 4 | Record whether the divisor is zero when known. Forget the result, matching the join of the two guard paths. |
| 8, 10 | Forget the loaded value or call result. |
| 9 | Preserve local facts across a store. |
| 11 | Mark the normal edge unreachable. |
| 12–15 | Record unsigned less-than, less-or-equal, equality or inequality in local 3 when both operands are known. |

[TransferTotal.compare](src/TransferTotal.antt) also covers a predicate
without the dummy destination used in a standalone comparison. Function 9
returns 0 for unknown, 1 for true and 2 for false. The caller needs one
additional level.

## From one transfer to the entry point

[TransferWalk.run](src/TransferWalk.antt) executes the live operation
case of function 12, subtracts one from the returned opcode position,
emits the exact slice and resumes the MIR loop. [TransferBlock.run](src/TransferBlock.antt)
composes these steps over a whole linear body. An unreachable remainder
uses the actual subtree scanner and emitter. The proof accounts for the
final frame, the copied interval, the saved output, the error word and
one unit of the shared visit quota per invocation of `walk`.

[TransferEntry.run](src/TransferEntry.antt) establishes the bootstrap
writes in function 0, then emits each header, clears the frame and calls
`walk`. With input length `n` and `i` words remaining, its
[loop invariant](src/TransferMain.antt) says the cursor is
`65536 - n + i`, the consumed words are already in the right place,
the input is intact, the error is zero and at least `i` visits remain.
At zero, byte readback supplies the installed stream.

## Where size stops being enough

[FrameLimit](mvp/abstract/FrameLimit.antt) nests a comparison of the
two unknown arguments in the true arm of the preceding comparison.
At budget 3, 125 levels succeed by the structural branch theorem
with 254 additional callers. At 126 levels the next frame base is
`16400 + 126 × 128 = 32528`, beyond the guard at 32512. The kernels
check admission, both input bounds, actual completion, error word
16387 equal to one, and return zero on **every** returning replay.
`impossible` rules out a successful optimizer certificate for any caller
bound and output. The 50,000-step search setting and 270 additional
callers construct the example only.

[The branch invariant](BRANCHES.md) now bounds simultaneous frames,
output, visits and callers for nested unknown tests. The [control
proofs](CONTROL.md) extend the output invariant to variable lengths
and charge every attempted body walk. [MixWalk](src/MixWalk.antt) now composes
these contracts and proves the peak output bound through all retries.
Both self-optimization runs and optimization of the importer use the
[whole-table theorem](MIXED.md).
Native relocation, wrapper initialization and launch safety are separate.

## Reproduce

From the repository root with the [pinned tools](README.md#reproduce),
run the library, generated executions and an end-to-end client.

```sh
make -C mir verify
make -C mir execution-test
make -C mir specialize-verify SOURCE=mvp/abstract/linear.mir BUDGET=16
```

The driver recognizes the packed shape and emits a witness checked
against the source by AnTT. Inspect `out/stack/custom/execution/src/RunClient.antt`
for the application of `Linear.generated`. The generated suite also checks
a separate two-function case with a self-call against an independent
bounded replay. The transfer regression threads the returned memory
through a move of the largest u64, an in-place increment to zero,
a true comparison, a guarded remainder with unknown divisor and a return.
