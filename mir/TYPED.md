# Translating the typed evaluator into graphs

[TypedKernel.preserved](src/TypedKernel.antt) connects the original
and specialized **typed control** of AnTT's proved evaluator. For any
generic entry, actual mode, initial heap and locals, shared effect
model, choice sequence and time index, the two runs have equal
observations. These include the heap, events of the transition, logical
stack, locals and completion or failure status.

The earlier [lockstep theorem](LOCKSTEP.md) starts at graph blocks
such as `branch 17 16`. This proof starts with a typed `SwitchInt`,
a numbered local, its operand form and type, and the original list of
switch cases. It computes the graph inside AnTT. The proof covers the
control subset used for specialization. Rust statements and calls
outside the evaluator still use shared handlers.

## What enters the proof

[The Rust exporter](direct/raw.rs) visits the optimized bodies in the
same rustc invocation that builds the specialized checker. For a base
function it records the original provider's result before any edits.
It records the final body for every generic and specialized entry.

| Exported data | What AnTT does with it |
| --- | --- |
| Local function `DefIndex`, version directory and policy | Resolve calls to a logical function and version, check each body's identity |
| Return and argument type IDs | Check mode type and position, version signatures, internal call arity, argument and destination types |
| Local numbers used outside copy, move or debug contexts | Exclude the designated Boolean from writes, address taking and other such uses |
| Copy, move and literal operands | Pick the actual at the callee's slot and classify it as fixed, inherited or dynamic |
| Switch discriminator, case list and default | Evaluate a mode switch at both Boolean values, retain other switches |
| Call destination type, return PC and optional cleanup PC | Preserve the call convention and normal and exceptional continuations |

[The packer](direct/pack.py) renumbers interned types by first appearance.
Zero denotes Bool. It assigns effect keys in source block order, reusing
the key for the same logical function and block in each output body.
[The Rust audit](direct/audit.rs) checks unchanged statement kinds,
cleanup flags, call operands and destination places. The separate
[listing extraction](direct/graph.py) assigns keys by textual equality
and supplies the expected graphs. The typed proof must reproduce those
graphs exactly.

For example, `eval::advance` has mode slot 3. Rust's local 0 is the
return place, so the protected local is 4. In source block 15 the
operand is `copy 4 0`, with type ID 0. The case for 0 goes to block 17
and the default goes to 16. The translator computes `branch 17 16`.
The two output dumps supply jumps to 17 and 16 respectively. Another
Boolean in local 5 has the same type but carries no mode fact.

## Proof structure

1. [Typed](src/Typed.antt) defines the representation, directory lookup
   and translation. [TypedCheck](src/TypedCheck.antt) validates the
   exported facts. The checker refuses a mode test that would erase a
   move. Calls retain both copies and moves.
2. [Lowering](src/Lowering.antt) defines a source machine. It fetches
   typed blocks, reads call arguments by slot, evaluates the switch
   table at the current value and enters callees by physical ID.
   The source and graph machines share the effect interface, stack
   representation and return convention. `argument` proves that reading
   the actual gives the value described by the translated argument.
   `one-step` proves equality of full transition results. `correct`
   extends that equality to every step index from any machine state.
   These lemmas also cover missing blocks and unresolved calls.
3. [KernelTyped](src/KernelTyped.antt) checks the real snapshots by
   reduction. They contain 44 input and 118 output bodies, 2,530 blocks
   and 270 internal call sites in total, with 16 type IDs. The input
   alone has 671 blocks. `stock` and `specialized` establish the two
   graph equalities. `operands` separately compares all internal call
   operands, destination types, dynamic discriminants, access sets and
   effect keys. This catches changes hidden by argument classification.
4. [TypedEffects](src/TypedEffects.antt) proves that a bulk replacement
   of values in Rattle locals confined to the exported access set
   preserves a protected formal. [TypedKernel.immutable](src/TypedKernel.antt)
   applies this to every row. The main theorem composes source
   translation, [graph preservation](src/KernelGraph.antt) and the
   inverse of output translation. Only physical version tags are
   erased when comparing original and specialized runs.

## Reproduce and inspect

Use the [pinned toolchain](DIRECT.md#reproduce) from the Mixie root.

```sh
make -C mir verify
make -C mir direct-probe
```

The first command checks the saved proof with both stock kernels.
The second regenerates all evidence, compares it with the saved files,
and checks the fresh cache using the stock and specialized executables.
Use `make -C mir direct` to skip GDB. The checked binary is installed
in `out/direct/antt-core` only after the requested tests pass.

The files in `out/direct/raw/` contain the typed operands. The older
`typed/` directory holds the Rust audit's graph exits. After the build,
`(cd mir && python3 -B -m direct.pack)` regenerates
`out/direct/KernelTyped.antt` without changing the saved proof.

[The negative tests](test_direct.py) alter copies of the raw dumps.
They require rejection at the expected declaration for each of six
changes. These introduce a moved test, forbidden local access, wrong
argument type, opposite recursive version, substitution of another
Boolean for the mode and substitution of a same-typed ordinary argument.

## Remaining trust boundary

The theorem starts at the serialized control representation. The rustc
query, exporter, type interning, version directory, access visitor and
packing of shared effects must reflect the actual compiler data.
The independent checks reduce the chance of an adapter error.

Rust still supplies the validity of operand reads, move lifetimes,
aliasing and pointer semantics. The local update lemma assumes that
updates are confined to the exported set. The execution model stores
the immutable Boolean separately. Deriving that model from Rust's
semantics of places, borrows and memory remains open. External calls,
drops, assertions and unchanged statements must have the same behavior
at corresponding points. Native code generation, linking and runtime
resource limits are outside the theorem.
