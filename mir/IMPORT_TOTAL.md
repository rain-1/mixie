# Successful MIR import from input conditions alone

The six functions of [import.word](mvp/import.word) reconstruct a program
from the prefix events of its Rattle MIR. For **every fitting admitted
function table**, [ImportTotal.import-all](src/ImportTotal.antt) constructs
a successful Rattle machine execution and proves exactly which words it
returns. No proposed output, search fuel or prior successful execution
appears among its premises.

## What counts as fitting

Let `fs` be the canonical MIR table and `ps` the module recovered by
[MIRFront](src/MIRFront.antt). Admission requires all three equations.

```text
MIRFront.recover fs   = some ps
ReflectCheck.valid ps = true
StageProgram.compiled ps = fs
```

In particular, recompilation must reproduce the complete MIR records.
For relocated input, apply this theorem after the checked local
renumbering. An arbitrary sequence of event words need not be admissible.

| Quantity | Condition |
|---|---|
| Input events `MIRWire.encode fs` | Each fits in u64, length n ≤ 30,000 words |
| Canonical image `ReflectCodec.encode ps` | Length m ≤ 32,768 words |
| Storage | One initialized 65,536-word arena with the input starting at 0 |

Both lengths can be computed before running the importer. The image
limit is separate from the optimizer's smaller 16,000-word input limit.

## Machine result

[ImportTotal.arena](src/ImportTotal.antt) allows any initialized arena
containing the events. Scratch cells and old output may contain stale
data. With the Words link environment and the canonical block, function
0 called with `(n, 0)` has a returning path with the following result.

```text
return value = final[30000] = 65536 - m
final[30001] = 0
final[0 .. 30000) = initial[0 .. 30000)
final[65536 - m .. 65536) = ReflectCodec.encode ps
```

The [machine certificate](src/FrameOps.antt) includes the reachable-state
safety invariant. Every finite returning replay agrees on the return value
and complete final byte memory. `execute` reads the suffix back from that
memory and `decode` proves that every such replay reconstructs **fs**.
The theorem concerns importing the client, even if running the client
itself would diverge.

The derived allowance is **2n + 5 additional callers**, or **2n + 6**
including the initial continuation. This conservative bound counts
callers, not stack bytes or steps. Rattle can still deny a stack
reservation. The proof constructs a successful path with sufficient
resources. It makes no claim that every OS launch supplies them.

## How the proof works

1. **Identify the executable.** [ImportTable](src/ImportTable.antt)
   records the six MIR functions. The [driver](mvp/execution.py) checks
   the full table against both the emitted seed and its rebuilt copy by
   definitional equality in `Execution.Bootstrap`.
2. **Recover facts lost during emission.** A MIR return has no destination
   or second operand. The image still needs the conventional local 1 and
   zero immediate. `MIRFront.recognize` supplies evidence for the implicit
   fields of moves, loads, stores and returns as it builds the code.
   [ImportAdmission](src/ImportAdmission.antt) and
   [ImportTree](src/ImportTree.antt) derive local bounds through updates,
   joins and loops from the existing validity check.
3. **Preserve the buffer across calls.** [Buf](src/ImportBuffer.antt)
   relates the original arena, current arena and accumulated suffix.
   [Operand encoding](src/ImportOperand.antt) and
   [action emission](src/ImportAction.antt) thread the actual memory
   through nested calls, including the zero sentinel and both halves of
   a u64 immediate. Every push preserves the suffix and event region.
4. **Consume precisely one subtree.** For any unconsumed event tail,
   [ImportLayout.Result](src/ImportLayout.antt) supplies the position j
   of that tail after a subtree starting at i. The
   [scan invariant](src/ImportScan.antt) proves i < j ≤ n. For any saved
   suffix s, if `emit c s` fits, the scan returns j and establishes the
   buffer invariant for `emit c s`. Flat instructions resume the same
   loop. A nested branch can call `scan → compute → scan`. Advancing by
   at least one word pays for those two callers from `2 * (n - i)`.
5. **Disambiguate the actual lookahead.** A conditional might resemble
   the guarded remainder macro. For a probe at k the signature requires
   words 1, 0, 2 and 24 at offsets 0, 4, 5 and 7. In an ordinary branch
   the first two would force the first arm to end at k + 5. The other
   two would start the second arm with an unguarded remainder, impossible
   for emitted code. `ImportLayout.miss` rules this out using the preserved
   input and the actual memory read by [the probe](src/ImportProbe.antt).
6. **Compose the table.** [ImportHandlers](src/ImportHandlers.antt) and
   [ImportSyntax](src/ImportSyntax.antt) cover all 16 operations and
   structured control. [ImportMain](src/ImportMain.antt) emits headers,
   resumes at each returned index and finishes exactly at n. Monotonic
   suffix growth makes the final image bound sufficient for every push.

## Self-application and tests

`Execution.RunImporter.generated` derives `ImportTotal.Implements` for the
actual table decoded from the optimizer's returned memory. It applies
[MIRReuse](src/MIRReuse.antt) and `ImportTotal.transfer` once. Every later
fitting admitted input then has a returning path on the optimized
importer with the same bound, cursor, extracted stream and decoded table.
The [mixed execution theorem](MIXED.md) now constructs that initial
optimization from the importer image and resource checks.

Run from the repository root with the [pinned tools](README.md#reproduce).

```sh
make -C mir verify
make -C mir execution-test
make -C mir specialize-verify SOURCE=mvp/abstract/recursive.mir BUDGET=3
```

The [deep fixture](mvp/abstract/Deep.antt) nests 14 branches. The kernels
check the structural proof, refusal at the old 24-caller search bound and
an independent successful replay at 40. [Stack tests](mvp/stack.py) also
exercise the seed, rebuilt and optimized GCC implementations at both exact
capacities, then one word over each. Overflow and GCC behavior here are
regression tests outside the universal success theorem.

[Optimizer execution](OPTIMIZER_TOTAL.md) now extends the structural
proof through both stages for straight-line clients and
[nested dynamic branches](BRANCHES.md). The importer itself
contains branches and loops, so optimizing it still uses bounded replay.
The [roadmap](ROADMAP.md) covers resource bounds and native launch safety.
