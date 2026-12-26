# Calls, return values and effects of the linked core routines (RIV-131)

Exact behavior of the 18 `core::` routines (244 instructions) that the pinned
producer links, proved from their instruction bodies over `MirSem.step` with the
`Heap` memory, and the general laws for composing calls.

## Replay

From `mir/`, with the toolchain of `rattle/antt` built (`make tools`):

    make check-corecalls source-corecalls

`check-corecalls` checks the source without a cache. `source-corecalls` runs
`check.py` for named theorems in both kernels, `differential.py` for comparison
with `Machine`, and `controls.py` for negative controls.

Generated modules and caches go to temporary directories. Expected last lines:

    PASS both kernels replayed the package; 210 named theorems, axioms: none
    PASS 105 runs (78 return, 27 fail), 18 of 18 core routines entered directly, 240 of 244 core instructions executed; ...
    PASS 389 negative controls refused: ...

`check.py` reports the dependencies for each named theorem and replays them in
both stock kernels.

The 4 instructions that never run are `goto`s right after a `Return` in the four
`RangeFrom`/`RangeTo` `get` bodies, which no jump targets; the script checks
that any instruction it did not run is of that kind.

## Pinned inputs

* `../instrtable/pinned/s.bin`, SHA-256
  `b123d384fbe714d82b7e675e69585b4f89b07356185c8312b596b3a115d6b560`, through
  `InstrTable` (RIV-128), `../mirsem` (RIV-129) and `../heap` (RIV-130).
* `../lowering/machine.py`, the model the runs are compared with.
* AnTT from the sibling `rattle` checkout (verified at `3237c149`), with the
  `nat` native extension.

## What is proved

A *summary* says that from a routine's entry frame, over **any** call stack,
exactly `n + 1` transitions give a stated result and the machine is still running
after `n`. The result is the value handed to the caller and the memory it leaves
behind, or the fault. Every summary is proved from the instruction body; none is
assumed.

| module | content |
| --- | --- |
| `Exec` | `n` transitions, segment composition, budgets; `call-enters`, `call-returns`, `call-faults`, `call-alive` for any caller and table |
| `Frames` | a return changes the destination local and no other (`caller-kept`) |
| `Len`, `Element`, `SplitAt`, `SplitAtMut` | `len`, `element`, `split_at`, `split_at_mut` |
| `Between`, `RangeIndex`, `RangeFromIndex`, `RangeToIndex`, `MutRange*Index`, `ToMut`, `FromMut` | the indexing routines |
| `RangeGet`, `RangeFromGet`, `RangeToGet`, `MutRange*Get` | the `get` routines: `Some` or `None`, never a fault |
| `OverflowingAdd` | wrapped sum and carry |
| `SplitFaults`, `IndexFaults`, `MutIndexFaults` | the failing inputs |
| `Views` | the returned slices as `Heap.Views` spans: split, separation, aliasing |
| `Charge`, `Append` | a store through `&mut`; a nested mutable call with stores, including what is committed before a fault |
| `Coverage` | the 18 routines, their 244 instructions and their 113 call sites in the producer table |

Failing inputs, for a slice of length `n` that starts `o` elements into an array
of `c` elements, asked to reach index `h`:

| condition | outcome |
| --- | --- |
| `c < o + h` | refusal: address outside the allocation (`memory-fault 4`) |
| `n < h` and `o + h ≤ c` | trap: strict arithmetic overflow |
| reversed range, `hi < lo` (indexing) | trap: strict arithmetic overflow |
| `get` past the end or reversed | returns `None` |

## Failing controls

`controls.py` pairs every false statement with a true one that is admitted and
replayed. Two examples: `len` of a four-element slice claimed to return 5 is
refused by `antt` as `TypeMismatch`; changing the one extraction in the body of
`len` so that it reads the pointer makes `Len.len-step0` fail to check.

## Assumptions

* The linked instantiations use `u64` elements (8 bytes). The summaries take the
  address of each element they form to fit: `(o + k) * 8 < 2^64`.
* Lengths, indices and words are below `2^64`, and the backing block is open and
  holds an array. Each theorem states its premises.
* A routine that uses temporary storage leaves one block behind (`holding`),
  which is never released, as in `Machine`.
* `Append` is stated for one layout: a one-word input, a one-word output, a
  cursor and a budget in separate cells. It is not a summary for all slices.
* The `nat` native extension computes arithmetic in both kernels.
* `Machine` is compared with, not trusted: the kernels reproduce its runs.

## Not covered (RIV-132 onward)

A format for checked segment certificates and the proof that replaying one is
sound; summaries of the producer's own routines built from these.
