# RIV-99 linked residual emitter

Run the production compiler and MIR interpreter from the repository root.

```sh
python3 -B mir/sol/bootstrap/emitter/check.py
```

The check compares each emitted word, exercises the recursive call to variant
zero, checks two distinct static environments for one callee, and verifies
reuse of the first environment after reaching the variant limit. It compares
the full caller output on both success and failure, including sentinels. One
case specializes a static branch and retains a branch driven by a runtime input.

## Entry and scratch

`emitter::emit_linked` takes the complete, structurally validated B1
specialization packet. Its parameters after the packet are disjoint mutable
slices for output, staging, memo entries, bindings, facts and analysis
scratch. It returns `(status, written)`. Success installs exactly the returned
prefix. Failure returns zero written words and preserves output. Scratch may
change on any return. This entry leaves packet validation and arena span
validation to its caller.

Allocate staging at least as large as output. Let S bound the static slots
of any program image in the packet, N bound its instruction count, and R
bound its register count. Allocate at least 2S binding words, N(1+2R) fact
words, and 2N analysis scratch words. The memo stride is one plus twice the
integer half of the actual bindings length. The memo capacity is its number
of complete strides. To obtain the requested variant budget V, allocate V
such strides. Otherwise the smaller of V and the memo capacity is used.
Insufficient scratch or step fuel returns BUDGET. Output exhaustion returns
CAPACITY. A zero variant limit returns BUDGET.

## Linked envelope version 2

The words are `[2, packet_length, variant_count, packet..., records...]`.
The packet is the original B1 request. Each record is
`[image_length, image...]` and its zero-based record index is its function
ID. Record zero is the entry. A variant image uses the B1 image header,
static signature, and instruction encoding, with the additional opcode 11.
The complete envelope consumes exactly the packet and all variant records.

Opcode 11 has the B1 call's operands with one extra final target variant ID.
The caller supplies the same consecutive dynamic registers and the same
static slots as the original call. A linked executor installs these bindings
in the target frame and executes the indexed variant. Opcode 8 retains the
original indirect call and executes the supplied B1 program image. A call
with an inconsistent signature retains opcode 8, including its B1
execution-time failure. A caller supplies the unbound entry slots in source
order. The entry combines them with bindings in the embedded packet before
starting variant zero. Its runtime word arity is preserved.

The memo key consists of the image identity and ordered typed static facts.
Image identities are packet offsets, with copies of the root image normalized
to its root offset. ID zero is reserved before analysis. Each newly seen key
reserves its ID before that variant's body is processed. Calls search the whole
memo, so recursive calls can refer to an ID whose body is pending. When a
new key would exceed the variant limit the call retains opcode 8, which
executes the original program for any valid environment. Already memoized
keys continue to link. Unknown program targets likewise remain indirect.

The emitter uses B2's single-image entry facts, with conservative dynamic
call results. A reachable static-word read with a known binding becomes a
literal load. A reachable branch with a known condition becomes a jump.
Instruction indices, load and output instructions, checked arithmetic,
and refusal instructions are preserved. Call dispatch, a static-word read,
and a selected branch each still take one instruction at execution time.
The output remains a linked envelope even when there are no indirect calls.
The proof of correspondence and full execution replay belong to B4.
