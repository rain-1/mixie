# Importing Rattle MIR into Mixie

[The frontend](src/MIRFront.antt) takes a list of upstream
`RattleLanguage.Syntax.Function` records. A successful import makes that
exact table available to the [self-specialized analyzer](ABSTRACT.md).
Words is the internal representation for this subset. The input can be
written directly as MIR without a Words source file.

## Try it

Use the [MIR toolchain](README.md#reproduce) from the repository root.

```sh
make -C mir mir-front
make -C mir mir-front SOURCE=mvp/abstract/recursive.mir BUDGET=3
make -C mir abstract-test
```

[The default example](mvp/abstract/join.mir) spells out the function
record. It assigns 7 to local 5 and compares that local to 7. The
optimizer removes the conditional, keeps the comparison's write to the
Boolean scratch local and returns the second argument plus one modulo
2^64. [The recursive example](mvp/abstract/recursive.mir) uses the
`make` and `imm` constructors for brevity. It makes a recursive call
and writes the result to shared memory on the way back.

The custom build writes `out/abstract/custom/optimized.mir` and
`verified.json` after both kernels check the certificates. The former
is a reusable table expression. The latter records input and output
streams and the budget. The formal original, output and proof terms are
in `client/src/Lib.antt` in the same directory. The generated C and shared
library are test artifacts.

## Contract and proof plan

1. **Recognize a candidate.** AnTT's `body` and `recover` traverse the
   MIR itself. They recover opcodes, nested continuations, call indexes
   and local counts. They match guarded remainder and masked memory
   access before ordinary arithmetic. An unsupported shape can return
   `none`. A successful proposal alone never licenses optimization.
2. **Check admission.** [The driver](mvp/mir_front.py) requires a proof of
   `Admitted fs xs`. For the recovered module P, the kernel checks all
   four equations below. The third compares entire records, including
   types, generics, operands, loop exits and function order. A candidate
   with the wrong guard or memory place fails even if the recognizer
   extracted plausible opcodes.

   ```text
   recover fs        = some P
   ReflectCheck.valid P = true
   compiled P        = fs
   xs                = encode P
   ```

3. **Prove the round trip.** For every admitted pair,
   `MIRFront.roundtrip` proves `AIProgram.load xs ≡ fs` using the codec's
   decode-after-encode theorem. There is no assumption that a Python
   parser correctly translated the instructions.
4. **Install a checked result.** Run the rebuilt analyzer on xs. For a
   returned stream ys the kernels require successful decoding and exact
   agreement with the reference pass at the requested budget. If ys
   loads to gs, `MIRFront.table` proves `Same fs gs` for all invocations,
   outcomes and event lists. `MIRFront.states` transports finite Rattle
   machine executions between identical endpoints in both directions,
   including memory and history. These theorems use the existing
   [Words link environment](src/Words.antt).

## Where the boundary lies

The input format is a trusted AnTT expression of type `List Function`
inserted into the generated project. The extension `.mir` here denotes
this expression, **not rustc's printed MIR**. The kernel checks the
reified terms. Text loading, source extraction, native execution through
GCC and exporting the resulting text remain outside the proof.

The supported calling convention takes a shared raw pointer and two u64
arguments and returns u64. Local 3 is Boolean, 4 is the masked address,
and locals 5 through 63 are available for word temporaries. Matching
covers the [16 handlers](src/Words.antt), structured conditionals and
loops, direct recursive calls and the two arena masks. [Admission](src/ReflectCheck.antt)
also checks initialized reads, indexes, callee bounds and control syntax.
The current driver limits input to 16,000 encoded words and loop budgets
to 0 through 16. Admission does not prove termination.

This is a proof-producing partial frontend. Its guarantee is soundness
for all certified imports. There is no completeness claim for arbitrary
MIR, even for semantically equivalent spellings of the supported patterns.
The negative suite changes a store address, callee index, operand
initialization, return type, guard and statement kind.

## Self-application and next work

The seed still boots from `analyze.word`. The driver extracts its 13
emitted MIR records, imports them independently, checks that the 2,743
recovered words match the seed image and runs the analyzer on those
words. The `self` project proves the result against the imported table.
This covers loops, calls and memory in the analyzer's own code.

[The executable frontend](STACK.md) extends this path. Run
`make -C mir specialize` for normalization, executable import and checked
export in the original local layout. The importer runs on its own
MIR events and the analyzer's. AnTT still checks the full input records
and generates the event stream. Run `make -C mir specialize-verify` to
[check both recursive executions](EXECUTION.md) and derive the restored
client from the optimizer's final memory.

[Universal import](IMPORT_TOTAL.md) proves that the executable importer
succeeds on every fitting admitted table. `MIRFront.recognize` records
the default fields inserted where MIR omits operands or destinations.
The public `body` projects the same code from that evidence. Admission
and the event format are unchanged.
