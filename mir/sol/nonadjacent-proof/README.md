# Nonadjacent borrowed-slice proof

From the repository root, with the sibling Rattle tools built as described
in [the MIR workflow](../../WORKFLOW.md), run

```sh
python3 -B mir/sol/nonadjacent-proof/check.py
```

[The proof](src/Lib.antt) shows that `PassDP.optimize` accepts the
Nonadjacent input and installs the call-free reverse scan. The machine
contract uses `DPLaw.transfer` to apply `TenChoices.Greatest` to the installed
code. The result is attainable by a legal nonadjacent selection, and every
legal selection scores at most that result. A successful machine execution
exists and every successful replay returns that score and preserves the
entire initial arena memory.

The proof takes an arena, a word offset and a list of natural-number input
values. The borrowed-slice model assumes `Span`, which says that the
consecutive arena words beginning at that offset contain the list. The
offset plus length must be at most 65,536, so all reads stay in the arena
and the 16-bit index mask preserves their offsets. The arithmetic certificate
`Fits houses` guarantees the candidate additions fit in u64, including
candidates that lose a comparison. The proof-side `eligible` predicate
checks both arithmetic premises and still requires `Span` for certification.

The fixtures cover an empty slice at offset 65,536, a singleton in the last
word, and a four-element slice ending at the arena boundary with score 11.
An out-of-range two-element slice and an in-range slice whose candidate
addition reaches 2^64 both fail `eligible`. The proof also shows that the
respective premises are impossible for those inputs. These are certificate
rejections at the proof boundary. [Borrow](src/Borrow.antt) derives `Span` from
`Layout`, which requires the agreed arena base and count, the capacity
bound and readable live elements at eight-byte strides. It uses
Rattle's pointer offsets and memory loads. The empty case requires no
loads. This is a caller obligation for the duration of the shared borrow.

`borrowed-run` establishes the [source contract](../nonadjacent-source/README.md)
precondition, gives an installed run returning the same `Scan.Loop` score
and proves that every successful replay preserves memory and reestablishes
the shared slice. `Scan.invariant` identifies that score with the solution
of the optimization problem. This relates the source and installed scan
through a shared specification, without assuming arbitrary raw pointers
satisfy the layout or claiming a compiler transformation of arbitrary slices.

The command elaborates into a fresh temporary cache and replays the
artifacts with both kernels and their native nat, char, and string
extensions. It checks that all twenty named claims have empty axiom
dependencies.
