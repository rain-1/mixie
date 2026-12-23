# Bootstrap executable semantics v1

Run from the repository root with
`TMPDIR=$PWD/out/expanded/temp python3 -B mir/sol/bootstrap/semantics/check.py`.
The golden fixture file gives the program images, concrete calls, expected
results and exact output prefixes. The replay compares all 65,536 arena
words, including the output suffix and locations outside both spans.

## Word ABI

Each word is an unsigned 64-bit integer. Spans are zero-based pairs
`(start, length)` measured in words of a 65,536-word arena. A span is valid
when its start is at most 65,536 and its length fits in the remaining
arena. Empty spans may share addresses. Nonempty borrowed input and mutable
output spans must be disjoint.

Each call reports a result code and written word count. Execution also
reports a return word. A successful call replaces exactly the first
`written` words of the output span. Failure reports zero written words
and a zero return word and preserves the entire arena. Read offsets are
relative to the borrowed span. Stores append to the mutable output span.
The reference evaluator buffers all stores until the outermost return.

| Code | Number | Meaning |
| --- | ---: | --- |
| OK | 0 | Completed successfully |
| INVALID | 1 | Invalid binding, signature, span, image or argument |
| BOUNDS | 2 | Read offset outside the borrowed span |
| CAPACITY | 3 | Output capacity exhausted |
| OVERFLOW | 4 | Checked addition exceeded the word range |
| REFUSED | 5 | Explicit program refusal |
| BUDGET | 6 | Fuel exhausted before completion |

## Images and execution

A program has an ordered static parameter signature with types `word` and
`program`, an arity of runtime word inputs, a finite word register file,
and a nonempty instruction list. Counts of static parameters, registers,
and instructions are each at most 65,536. A program value is a validated
image of this same format. Passing a program to itself requires only two
references to one finite image. Program values occupy static slots, and
call sites check each callee's parameter signature against the supplied
values.

The word encoding is `[1, static_count, runtime_arity, register_count,
instruction_count, static_types..., instructions...]`. The static type
tags are 0 for word and 1 for program. Each instruction is encoded as
`[opcode, operand_count, operands...]`. The JSON fixture representation
uses opcode and type names. Decoding consumes the complete image. When
serialized as bytes, words are little-endian.

Runtime word inputs initialize the first registers, and all other
registers start at zero. Execution starts at instruction index zero.
Each attempted instruction costs one unit of global fuel, including call
and return. All call frames share the borrowed input, output cursor and
fuel. A callee returns one word to its caller's destination register.
Fallthrough advances by one instruction. Decoding rejects undefined
registers and instruction targets, and rejects an image that can fall
through past its final instruction.

| Opcode | Mnemonic | Operands | Behavior |
| ---: | --- | --- | --- |
| 0 | const | dst, word | Assign the literal word |
| 1 | static | dst, slot | Assign the static word |
| 2 | add | dst, lhs, rhs | Assign checked unsigned sum |
| 3 | eq | dst, lhs, rhs | Assign 1 on equality or 0 |
| 4 | load | dst, index | Read at the offset held by index |
| 5 | emit | src | Append one word to output |
| 6 | jump | target | Continue at target |
| 7 | branch | cond, yes, no | Select yes for nonzero cond and no for zero |
| 8 | call | dst, slot, first, count, static_slots... | Invoke the program at slot with count consecutive word registers starting at first and with the listed static arguments |
| 9 | return | src | Return the register word |
| 10 | refuse | | Abort with REFUSED |

## Specialization call

`specialize(arena, borrowed_request, mutable_output)` consumes a word
packet `[1, steps, variants, image_length, binding_count, image...,
bindings...]` from the full borrowed span. Each binding is
`[static_slot, payload_length, payload...]`. Binding slots are strictly
increasing. A word payload has length one and contains the word. A program
payload contains the complete word encoding of its image. The image
signature determines each payload type. The codec handles partial
bindings, including supplying a program image as the program parameter
of that same image.

The step and variant budgets cap specializer work and distinct residual
variants for the request. Output capacity is the mutable span length.
A successful call writes exactly one residual image. Its word-input
arity matches the source, and its parameter signature consists of the
unbound static slots in source order. The residual and source must agree
on returned words, committed writes and refusals for valid remaining
arguments and adequate execution budgets. Specialization work fuel and
execution fuel are independent. If the specializer cannot produce a
complete residual within its budget, it returns BUDGET with no output.
A malformed packet returns INVALID, and an image that exceeds output
capacity returns CAPACITY. The caller may install only a complete image
from a successful call.

This directory supplies the image and request codecs, executable source
semantics, and goldens. The implementation and proof of specialization,
including fuel accounting for its analysis and emission, belong to B2–B4.
The evaluator assumes enough host memory for its frames and output buffer.
