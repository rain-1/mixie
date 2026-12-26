# Typed MIR transitions and exact arithmetic (RIV-129)

What one instruction of the pinned producer does, over the table bound by
`../instrtable` (RIV-128): `Machine.call` of `../lowering/machine.py`, restated
in AnTT with a parameterized memory and checked values.

## Replay

From `mir/`, with the toolchain of `rattle/antt` built (`make tools`):

    make check-mirsem      # includes: antt check --no-cache sol/bootstrap/mirsem/src
    make source-mirsem     # includes the four scripts below

    cd sol/bootstrap/mirsem
    python3 -B check.py          # fresh cache, named theorems in both kernels
    python3 -B differential.py   # real producer functions against Machine
    python3 -B edges.py          # operator grids and synthetic programs
    python3 -B controls.py       # negative controls

The scripts put generated modules and caches in temporary directories. Nothing
generated is committed.

## Pinned inputs

* `../instrtable/pinned/s.bin`, SHA-256
  `b123d384fbe714d82b7e675e69585b4f89b07356185c8312b596b3a115d6b560`, as
  decoded into `InstrTable.Table.producer-table`: 36 functions, 3,701
  instructions.
* AnTT from the sibling `rattle` checkout (verified at `3237c149`), with the
  `nat` native extension.

## Modules

| module | contents |
| --- | --- |
| `Value` | `u32`, `u64`, `usize`, the non-negative `i32` counter, `bool`, unit, opaque pointers, structs, arrays |
| `Fault` | `trap` (overflow, divide by zero) and `refuse` (with a reason), kept apart |
| `Arith` | binary operators, comparisons, `Not`, casts; strict and wrapping modes |
| `Syntax` | total `decode` from a table `Op` to a typed instruction |
| `Typing` | runtime conformance of a value to a resolved table type, deep for aggregates |
| `Memory` | the memory interface: load, address, store, allocate, static, addr, with-addr |
| `Frame` | typed locals and arguments; every write is checked against the declared type |
| `Step` | one transition: assign, store, allocate, call, branch, goto, return |
| `Run` | fuel-indexed execution; one unit per instruction across all frames |
| `Determinism`, `Preservation`, `ArithLaws`, `Pinned` | theorems |
| `Reference` | a transcription of `Machine`'s cells, for tests only |

## Expected result

`antt check`: 0 rejected, no warnings. `check.py` replays 39 named theorems in
both stock kernels with `axioms: none`, and prints what each rests on.

| theorem | statement |
| --- | --- |
| `Determinism.classes-differ` | return, trap, unsupported and exhaustion outcomes are never equal |
| `Determinism.no-fuel-exhausts` | no budget gives `exhausted` |
| `Determinism.run-more`, `run-deterministic` | a final outcome is unchanged by more budget; any two sufficient budgets agree |
| `Determinism.steps-deterministic` | the one-step relation has at most one successor |
| `Preservation.write-preserves`, `make-frame-typed` | writes and fresh frames keep locals typed |
| `Preservation.start-typed`, `step-preserves`, `reachable-typed` | every reachable configuration has typed locals in every frame |
| `Preservation.returned-typed` | a returned value has the returning function's declared type |
| `Preservation.pure-step-keeps-memory` | only store and allocate change memory |
| `ArithLaws.{add,sub,mul,div}-exact` | the operation of ℕ when the result fits |
| `ArithLaws.add-overflows`, `sub-underflows`, `mul-overflows`, `div-by-zero` | the trap otherwise |
| `ArithLaws.{add,sub,mul}-wraps` | reduction modulo the width |
| `ArithLaws.{eq,ne,lt,le,gt,ge}-exact` | unsigned comparisons |
| `ArithLaws.counter-*` | signed counter overflow, negative result and ordering |
| `ArithLaws.word-range`, `binary-closed`, `complement-closed`, `cast-closed`, `cast-exact` | results have the operand or target type and are in range |
| `Pinned.producer-instruction-count`, `producer-well-formed` | all 3,701 instructions decode; constants fit their types; operators and casts are defined at their types; locals, branch targets, fall-throughs and call arities are in range |

`differential.py`: 50 runs of real producer functions (16,408 instructions),
comparing outcome, every memory cell, the (function, pc) trace and the exact
budget. They execute 1,577 of the 3,701 instructions in 32 of the 36 functions.
`edges.py`: 2,137 operator cases and 25 synthetic programs.

## A failing control

In `src/Arith.antt`, replace `unsigned-add strict k a b = checked k (a + b)`
with `reduced k (a + b)`: `antt check` then refuses
`ArithLaws.add-overflows` with `TypeMismatch`. `controls.py` does this and the
rest of its 121 controls:

| group | count | refused by |
| --- | --- | --- |
| false arithmetic, comparison, signedness, width, type, unknown-operation and control-flow statements | 87 | `antt`, `TypeMismatch` |
| tampered result, memory, trace or budget of a real run | 10 | `antt` |
| tampered function against the static check | 8 | `antt` |
| wrong semantics (source mutants) | 12 | a named theorem, or true run statements |
| tampered core text | 4 | `antt-core`, both kernels |

Each false statement has a true twin that is admitted and replayed.

## Where this differs from `Machine`

| case | `Machine` | here |
| --- | --- | --- |
| strict overflow, divide by zero | `Unsupported` / `ZeroDivisionError` | `trapped` |
| signed counter leaves `[0, 2^31)` | one refusal | overflow traps; a negative difference is refused |
| arithmetic or ordering on `bool` | computes at width 1 | refused |
| `i32` wrapping mode, other signed operators | mode ignored | refused |
| `Rem` and other operators outside the fragment | may compute | refused |
| size of `bool` | 0 | refused (unknown layout) |
| values of the wrong type | not checked | refused (`ill-typed`) |

The producer's operators and casts are all inside the fragment
(`producer-well-formed`), and the differential runs agree with `Machine`. Nothing
proves statically that no run reaches an ill-typed value.

## Scope left to later work

* **RIV-130**, now in `../heap`. The real memory model: allocation identity,
  offsets, lifetimes, aliasing and views, and the separation and frame laws of
  `Memory`. Loads and stores here are calls to the interface, and no law of it
  is assumed. `Reference.antt` is a test model, not that model.
* **RIV-131.** Summaries of the linked core routines (`len`, `index`,
  `split_at_mut`, `overflowing_add`), return values and effects across calls,
  and caller frame preservation.
* **Not proved here:** progress, or that the producer never traps or is refused.

## Remaining assumptions

1. The AnTT elaborator, the two stock kernels and the `nat` native extension.
2. These definitions transcribe `Machine`. Nothing proves either against
   Rattle's MIR semantics.
3. The table and its wire grammar, as in `../instrtable/README.md`.
4. The differential covers the runs listed, not every input.
