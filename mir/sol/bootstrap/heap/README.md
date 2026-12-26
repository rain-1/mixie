# Heap separation, mutable slices and frame preservation (RIV-130)

The memory of record behind `MirSem.Memory`, with the laws that say what a
write, an allocation or a release leaves alone.

## Replay

From `mir/`, with the toolchain of `rattle/antt` built (`make tools`):

    make check-heap source-heap

`check-heap` checks the source without a cache. `source-heap` runs `check.py`
for named theorems in both kernels, `executions.py` for comparison with
`Machine`, and `controls.py` for negative controls.

Generated modules and caches go to temporary directories.

## Pinned inputs

* `../instrtable/pinned/s.bin`, SHA-256
  `b123d384fbe714d82b7e675e69585b4f89b07356185c8312b596b3a115d6b560`, through
  `InstrTable` (RIV-128) and the transitions of `../mirsem` (RIV-129).
* `../lowering/machine.py`, the model the runs are compared with.
* AnTT from the sibling `rattle` checkout (verified at `3237c149`), with the
  `nat` native extension.

## The model

* An allocation is a block at a position in a list. Identities are never reused.
* A block has a lifetime bit, a read-only bit and a value that may be unset.
* A pointer is an allocation, an optional element offset, a (variant, field)
  path and a write permission. Statics give read-only pointers.
* A view (`Span`) is an allocation, a start, a length and a permission.
* Granularity is one element or field, not bytes.

| refusal (`memory-fault n`) | n |
| --- | --- |
| uninitialized storage | 1 |
| one past the end (load or store), field index past the arity | 2 |
| write to read-only storage, release of a static | 3 |
| address outside the allocation or in storage with no array, unknown allocation or static | 4 |
| inactive variant | 5 |
| wrong shape (field of a non-struct, offset after a field) | 6 |
| write through a shared pointer or view | 7 |
| use after the lifetime ended | 8 |
| view index out of bounds | 9 |
| split or subslice out of range | 10 |
| two overlapping views taken as mutable | 11 |

## Expected result

`antt check`: 0 rejected, no warnings. `check.py` replays 114 named theorems
(80 general, 34 concrete witnesses) in both stock kernels with `axioms: none`,
and prints what each rests on.

| theorem | statement |
| --- | --- |
| `Laws.read-after-write` | the place just written reads as the value written |
| `Laws.write-frame` | a write changes no separate place: same value or same refusal |
| `Laws.allocate-frame`, `allocate-fresh`, `allocate-uninitialized` | allocation changes no other identity; the new one is separate and unset |
| `Laws.release-frame`, `release-ends`, `stale-read`, `stale-write` | release affects one allocation, which then refuses every access |
| `Laws.{write,allocate,release}-keeps-ended` | nothing revives it |
| `Laws.readonly-never-written`, `{write,allocate,release}-keeps-frozen` | read-only blocks never change |
| `Laws.frozen-pointer-never-writes` | no write through a shared pointer |
| `Views.split-left-index`, `split-right-index`, `split-lengths`, `subspan-index` | split and narrowed views index the original |
| `Views.split-separate`, `split-writes-independent` | the halves share no element; a write through one is invisible to the other |
| `Views.set-frame`, `set-keeps-allocations`, `set-other-index` | a store leaves separate views, other allocations and other elements |
| `Views.empty-separate`, `adjacent-separate` | empty and adjacent views are separate |
| `Views.disjoint-sound`, `overlap-witness` | the disjointness decision is sound, and each rejection names a shared element |
| `Views.alias-sees-write` | overlapping views, and a view with itself, see the write |
| `Views.both-mutable-exclusive`, `both-mutable-refuses-overlap` | two mutable views are granted only when writable and separate |
| `Views.released-view-is-stale`, `shared-never-writes` | stale and shared views |
| `Views.element-projection`, `projection-past-end` | `Element`/`Further` compute the view's element pointers, up to one past |
| `Copy.copy-frame`, `copy-keeps-view`, `copy-correct` | a copy changes only the destination; with separate views it copies the source |
| `Steps.step-change` | one instruction leaves memory, writes one place, or allocates |
| `Steps.step-frame`, `step-store-visible`, `step-finished-memory` | the frame rule for a transition |
| `Steps.step-keeps-{flags,frozen,ended,sound}`, `reachable-keeps-{frozen,sound}`, `run-keeps-frozen` | no transition ends a lifetime or changes a static |
| `Steps.sound-checked` | a decision that establishes the statics invariant |

`executions.py`: the 50 producer runs of `../mirsem` (16,408 instructions, with
`split_at`, `split_at_mut`, `from_mut` and ranged indexing), its 25 synthetic
programs and 23 programs that alias or fault, over `Model.heap-memory`. Outcome,
every memory cell, the (function, pc) trace and the exact budget agree with
`Machine`. Each producer run also checks `sound-check` on its initial memory.

## A failing control

In `src/Model.antt`, replace `may-write false = fault m-shared` with
`may-write false = done true`: `antt check` then refuses `Laws.writable-inv`.
`controls.py` does this and the rest of its 105 controls:

| group | count | refused by |
| --- | --- | --- |
| false statements about concrete accesses | 61 | `antt`, `TypeMismatch` |
| a theorem applied without its separation premise | 3 | `antt`, `TypeMismatch` |
| tampered result or memory of a real run | 11 | `antt`, `TypeMismatch` |
| wrong memory semantics (source mutants) | 24 | a named declaration |
| tampered core text | 6 | `antt-core`, both kernels |

Each false statement has a true twin that is admitted and replayed.

## Scope left to later work

* **RIV-131.** The view operations here (`split-at`, `copy`, `both-mutable`) are
  specifications. The linked `split_at_mut` and `index` bodies and their view
  properties are handled in `../corecalls`.
* **Lifetimes in transitions.** Neither `Machine` nor `MirSem.Step` ends a
  storage scope, so no execution releases anything. `release` and the stale
  pointer laws are about the model's operations.
* **Borrowing.** No instruction creates a shared view or checks exclusivity.
  Overlapping writable pointers alias, and `both-mutable` is a check a caller
  makes. Pointers are read-only in execution only if they come from a static.
* **Memory typing.** A store does not check the value against the pointee type,
  and `Preservation` types locals only.

## Remaining assumptions

1. The AnTT elaborator, the two stock kernels and the `nat` native extension.
2. This model and `MirSem` transcribe `Machine`. Nothing proves either against
   Rattle's MIR semantics.
3. The table and its wire grammar, as in `../instrtable/README.md`.
4. The runs compared are those listed, not every input. `release`, shared views
   and `both-mutable` have no counterpart in `Machine`.
