# Specializing checker fragments over a term arena

Two examples now use memory while specializing MIR. One compares record
field labels. The other checks a closed lambda term against a simple arrow
type and restores a private scope as it returns.

From the Mixie root, follow the [setup instructions](README.md#reproduce)
and run

```sh
make -C mir arena    # print the specialized label check, scope results and two residuals
make -C mir verify   # fresh cache, both kernels and differential tests
```

## What the generated checkers do

Take two distinct base types A and B. For each of the following terms, the
generated MIR takes a bit choosing the result type. The argument types stay
fixed at A and B.

| Term | A → B → A | A → B → B | MIR after specialization |
| --- | --- | --- | --- |
| `λ x y. x` | Accept | Reject | Negate the result-type bit |
| `λ x y. y` | Reject | Accept | Return the result-type bit |

[Scope.antt](src/Scope.antt) constructs the recursive MIR source. It reads
a term tag and either a child handle or a de Bruijn index. Entering a lambda
saves the old slot, writes the domain type, calls the same function on the
body, and restores the slot on either Boolean return. A variable first
checks `index < depth`, then looks up `depth - 1 - index`. A variable can
finish the check only after consuming all the arrows. The fragment accepts
only LAM and BVAR with nondependent arrows over canonical base type IDs.

[ProjectScope.antt](src/ProjectScope.antt) requires four successful execution
certificates, one per cell of the table. Each proves the two words in private
scratch storage can be read back as 91 and 92. These sentinel values differ
from both base type IDs. The four verdicts encode a Boolean MIR program.
The existing third projection generates the compiler, which specializes on
the selected binder. The theorem `end-to-end` gives a replay of the original
checker, a restoration proof and a proof that the residual MIR returns the
same verdict for either result type. The theorem `rule` checks the verdict
against the table above.

The two-bit interface is an explicit finite bridge to the earlier Futamura
proofs. The effectful evaluator runs in AnTT. Self-application of that
evaluator and specialization of arbitrary kernel code remain open.

## Record labels

The upstream [record check](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/kernels/proved/kernel/src/check_data.rs#L9-L29)
guards `same_labels` by comparing the two child counts. The
[store](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/kernels/proved/store/src/raw.rs#L226-L267)
can represent an auxiliary word inside a handle or inside an allocated
node. Child lookup asserts that the index is in bounds.

[Labels.antt](src/Labels.antt) implements the length guard and an actual
MIR loop. Each iteration loads the two handles, checks the indices and
compares their 64-bit auxiliary words. A mismatch ends the loop before
any later children are read. Handles may differ for matching labels.
The example uses left handles `[0, 1]`, right handles `[2, 1]` and auxiliary
words `[7, 42, 7]`. It specializes to a zero-argument function returning
true. Changing the last auxiliary word changes the snapshot and requires
a new certificate.

[`Labels.specialize`](src/Labels.antt) returns an optional certificate.
A successful certificate carries the bit, the residual function and both
proofs. The theorem `agreement` replays the source starting and ending
in the same memory and gives the residual's pure return. A Boolean false
means a mismatch. A missing certificate means the evaluator did not
establish a result. In particular it never turns a failed memory access
or insufficient evaluation depth into a label mismatch.

## Representation and proof boundary

* [Arena.antt](src/Arena.antt) gives each column a separate Rattle block
  with provenance. Columns use little-endian 64-bit words and have room
  for 8,192 entries. Oversize columns have no readable extent. Values
  outside the word range map to uninitialized bytes. Child handles are
  dense indices. Bounds checks precede pointer arithmetic so that a large
  offset cannot wrap to an earlier valid word.
* [ReadOnly.antt](src/ReadOnly.antt) and [Reduce.antt](src/Reduce.antt)
  certify pure returns, silent loop steps and loads from a fixed snapshot.
  The evaluator combines statement proofs with Rattle's bind and loop
  laws. This avoids normalizing the entire coinductive execution tree.
* [Execute.antt](src/Execute.antt) and [Engine.antt](src/Engine.antt)
  additionally certify stores and recursive direct calls in the
  monomorphic Boolean-returning fragment. The execution depth bound is
  configurable. The demo uses 64 and two slots. `Scope.check-with`
  accepts a depth budget and initial scratch contents. The same three-binder
  term succeeds with three slots and yields no certificate with two.
* [Replay.antt](src/Replay.antt) eliminates the evaluator's composition
  rules. Each replay follows actual tree nodes with Rattle's `enter` and
  `perform_memory`. This is a finite single-thread statement assuming
  successful frame reservations and private memory. It does not account
  for scheduling, concurrent mutation, world history or stack exhaustion.
  The separate [whole-machine preservation theorem](RECURSION.md) still
  applies to the earlier program transformation. Replacing a computation
  on a private snapshot with its verdict preserves the result under the
  stated assumptions, without claiming equality of its memory traffic.

## What was checked against upstream

[test_arena.py](test_arena.py) compiles the original Rust `same_labels`
function with the pinned kernel's store and overflow checks enabled. It
constructs real trees, applies the length guard, and asks AnTT to check
the corresponding MIR result for each of 39 cases. The suite covers
empty and unequal lengths, duplicates, reordered fields, late mismatches,
and high bits through the maximum unsigned 64-bit value. It also checks
that a deliberately wrong high-bit proof fails.

For the lambda cases the test writes four actual AnTT declarations and
compares acceptance or a type mismatch with the emitted functions. The
MIR fragment follows the binder and lookup pattern in
[`check_lam`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/kernels/proved/kernel/src/check.rs#L232-L243)
and [scope management](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/kernels/proved/kernel/src/scope.rs#L38-L64).

These are differential tests of a hand-written translation. The proofs
begin at MIR. The dense arena is a logical view of the store, and the
Rust packing and lowering remain outside the proof. [Dependent checking](DEPENDENT.md)
extends this work to closure instantiation and conversion and tests
snapshots of compact and wide closures from the Rust kernel.
