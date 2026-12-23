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
rejections at the proof boundary. Executable rejection and the correspondence
between a production `.rt` borrow, its lifetime and layout, and this arena
`Span` remain part of the production bridge. The MIR proof establishes
read-only behavior for the modeled call on the fixed arena.

The command elaborates into a fresh temporary cache and replays the
artifacts with both kernels and their native nat, char, and string
extensions. It checks that all fourteen named claims have empty axiom
dependencies.
