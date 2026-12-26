# Pinned producer bytes bound to a checked instruction table (RIV-128)

The linked producer image is 54,072 literal bytes. AnTT decodes them itself,
checks the result, lowers every body, and proves the result equal to a
committed table. Python only writes witnesses. The kernel accepts a generated
literal only if it equals what the decoder computes.

## Replay

From the Mixie root, with the pinned Rattle checkout beside it (`make -C mir
tools` builds `antt` and `antt-core`):

```sh
make -C mir check-instrtable     # refresh check and frontend replay
make -C mir source-instrtable    # both stock kernels, then every negative control
```

`check.py` takes about 20 seconds. `controls.py` takes about five minutes.

## Pinned inputs

| input | value |
| --- | --- |
| `pinned/s.bin` | 54,072 bytes, SHA-256 `b123d384fbe714d82b7e675e69585b4f89b07356185c8312b596b3a115d6b560`, equal to `../futamura/stages.json.xz["s"]` |
| MIR payload inside it | 51,239 bytes, SHA-256 `204aa03d3ebdfc3a3e6f3384dab906db9af0c5b736c12ddf9d0268c32a098ae3` |
| compiler id | `178810e5606b0129` |

The kernel does not compute SHA-256. `Pinned.antt` spells the bytes out, so the
binding is literal byte identity. The digests are checked by `witness.py`.

## Expected result

36 functions (18 of them `core::` helpers, 244 instructions), 14 declarations,
3,701 lowered instructions and 156 call edges. By kind: 2,702 assign, 409 goto,
216 branch, 156 call, 118 return, 86 store, 14 allocate.

Named declarations, all replayed by `antt-core --kernel both` with
`axioms: none`:

| declaration | statement |
| --- | --- |
| `Bind.decode-pinned` | `decode-image pinned-image ≡ ok producer-table` |
| `Bind.encode-pinned` | `encode-image producer-table ≡ ok pinned-image` |
| `Bind.decode-canonical` | for every input: `decode-image b ≡ ok t → encode-image t ≡ ok b` |
| `Bind.bytes-eq-sound` | `bytes-eq xs ys ≡ true → xs ≡ ys` |
| `Bind.bind-sound` | for every input: `bind-image b ≡ ok t → (b ≡ pinned-image) × (t ≡ producer-table)` |
| `Bind.bind-pinned` | `bind-image pinned-image ≡ ok producer-table` |
| `Accounting.coverage-complete` | the (function, pc, byte offset) positions of the table equal the 3,701 coverage rows |
| `Accounting.*-count` | the totals above |
| `Accounting.lookup-total` | every referenced function id has a successful `lookup` |
| `Lookup.lookup-*` | 36 function and 14 declaration lookup lemmas |

Dependency sizes reported by `antt-core --show` (identical audit in both
kernels, "rests on N other items"): `decode-pinned` 418, `encode-pinned` 576,
`decode-canonical` 513, `bind-sound` 573, `bind-pinned` 554,
`coverage-complete` 87, `lookup-total` 236, `lookup-projection-project` 75.

## What the decoder checks

`decode-image` returns an error with a reason unless all of these hold.

* Container: every element below 256, header version 4, unbound, exact length,
  zero padding.
* Unit: compiler header, empty versions table, three section checksums, canonical
  compact integers, flags, enum tags, exact lengths of items and lists, no
  trailing bytes. Tags the pinned producer does not use are `unsupported`.
* Linking: the entry is the first function, matches the header id and takes a
  `u64` first; unique ids and names; `symbol-id name == id` (or
  `generated_<hex>`); every reference resolves to the right kind with the right
  arity; every item is reachable from the entry.
* Lowering: no `Exit` beyond the enclosing blocks; every branch, goto and
  fallthrough successor is inside the body.
* Types: every local index is within inputs plus locals, and each instruction
  agrees with the declared types. This includes projections through declared
  layouts and call signatures under the caller's generic arguments. The one
  latitude is that a plain copy may convert between `NonNull` and
  `RawPointer`; the pinned MIR does so in both directions.
* The entry control records equal the description of the entry body.
* Re-encoding the table reproduces the input.

`bind-image` then requires byte identity with the pinned image. Structural
checks alone cannot do that: an in-range `Exit` shift, or an exchange of two
callees with the same signature, is still well formed.

## A failing control

`controls.py` runs 56 controls. For each image mutant, `antt` and both kernels
accept `bind-image mutant ≡ error <reason>`, and `antt` refuses
`bind-image mutant ≡ ok producer-table` (exit 1, `TypeMismatch`). Nine more
edit the generated literals or theorems and require the named declaration to be
refused. The same harness first accepts the unmodified image.

| control | mutation | reason |
| --- | --- | --- |
| N1a-c, N2a-f | truncated, extended, misframed | `truncated`, `checksum`, `trailing`, `framing` |
| N3, N4, N10 | duplicate id, duplicate name, swapped ids | `duplicate-id`, `duplicate-name`, `symbol-id` |
| N5a, N5b | `Exit` depth 0 to 1 or 5 (in range) | `image-mismatch` |
| N6 | `Exit` depth 200 | `exit-out-of-scope` |
| N7a, N7b, N12c | entry record target or opcode | `record-mismatch` |
| N8a-c | changed local, return or tested type | `local-type` |
| B3, B4a, B4b | missing final return, bad local, bad field | `bad-target`, `local-index`, `field-index` |
| N9a | callee swapped, same signature | `unreachable-item` |
| N9b, N9c | callee swapped, different types | `local-type` |
| N9d | two colliding callees exchanged everywhere | `image-mismatch` |
| N9e-g | unknown id, wrong item kind, generic arity | `missing-item`, `item-kind`, `arity` |
| N11a-c | flipped bit, element 256, compiler id | `checksum`, `byte-range`, `header` |
| N12a, N12b, N12d | unknown tag, unused tag, `Add` to `Sub` | `unsupported`, `unsupported`, `image-mismatch` |
| N13a-g | padding, version, entry, bound, size | `padding`, `version`, `entry`, `bound`, `checksum` |
| N14a, N14b | limits section changed | `image-mismatch`, `checksum` |
| N15 | non-canonical compact integer | `noncanonical` |
| W1-W9 | edited table, coverage, count, lookup, pinned chunk | named declaration refused |

## Differences from the specification comment

* The table keeps payload order, not ascending id, so that `encode-image`
  reproduces the bytes. Ids are checked unique and lookup is by id.
* `pinned-image` is unpacked from 32-byte chunks rather than written as 54,072
  list elements.
* Changed local types (N8) and most callee swaps (N9) are refused by the
  structural checks, before byte identity is consulted.
* Call edges are derived from the table (`Query.edges`) rather than stored.

## Remaining assumptions

1. **Trusted base.** The AnTT elaborator and the two stock kernels, and the
   `nat` native extension, as for RIV-126.
2. **Wire grammar.** `Schema.antt` is generated from `../linked/schema.py`, which
   transcribes the compiler's field order. It is not proved against Rattle's
   sources.
3. **Lowering and type rules.** `Lower.antt` and `Types.antt` are the
   definitions of record here. `witness.py` requires its own lowering to agree
   instruction for instruction with `../lowering/machine.py`, and the kernel
   requires `Lower.antt` to agree with that witness, on the pinned producer only.
4. **Semantics.** Nothing here says what an instruction does. Constant ranges,
   transitions and core helper behaviour belong to RIV-129 and RIV-131.
5. **Provenance.** That a fresh toolchain build still reproduces `s.bin` is
   checked by `../producer7/correspondence.py`, not here.

## Files

| file | contents |
| --- | --- |
| `src/Bytes, Checksum, Schema, Wire, Unit` | total readers and writers |
| `src/Lower, Link, Types, Image` | lowering, the checks, `decode-image`, `encode-image` |
| `src/Pinned, Table, Fn/, Coverage, Lookup` | generated witnesses |
| `src/Bind, Accounting, Query, Terms` | theorems and accessors |
| `witness.py`, `schema_gen.py` | untrusted generators; `--check` detects stale files |
| `check.py`, `controls.py`, `common.py` | kernel replay and negative controls |
