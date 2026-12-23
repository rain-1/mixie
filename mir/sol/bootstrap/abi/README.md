# Checked bootstrap word arena

The arena has exactly 65,536 unsigned 64-bit words. A span is a start
and length measured in words. Validate `0 <= start <= 65536` and
`0 <= length <= 65536 - start` before computing its end. Nonempty
spans are disjoint and may touch at an endpoint. Empty spans may share
an address with either span, including the one-past-end address 65,536.

[`arena.run`](arena.py) validates both spans and lends the entry a read-only
input view and an append-only output buffer. A load takes a zero-based
input offset. Each emission consumes one output word. A successful entry
returns one scalar word and commits its staged output to the arena starting
at the output base. The written count gives the exact valid prefix. The
rest of the arena, including unused output capacity and the input, retains
its original contents. The adapter snapshots the borrowed words in Python.

The adapter uses the types and status numbers from the
[executable semantics](../semantics/reference.py).

| Code | Number | Condition |
| --- | ---: | --- |
| OK | 0 | The entry returns a word and the staged prefix commits |
| INVALID | 1 | Malformed arena, span or word, or intersecting nonempty spans |
| BOUNDS | 2 | Load offset is outside the borrowed input |
| CAPACITY | 3 | Emit would exceed output capacity |
| OVERFLOW | 4 | Checked addition exceeds the largest word |
| REFUSED | 5 | The entry explicitly refuses |
| BUDGET | 6 | The entry exhausts its execution budget |

A typed failure returns zero written words and a zero scalar. It discards
every staged word. The caller owns the arena for the duration of a call.
The entry is trusted to access it through the adapter, propagate typed
failures, and account for its own execution budget. Python exceptions
outside the typed ABI propagate before the commit.

[`Lib.antt`](src/Lib.antt) proves that each checked read and write lands
below word 65,536. Its pointwise commit model proves preservation for
every address outside the emitted prefix. The borrowed-span corollary
uses disjoint interval order and the capacity bound. Empty input has no
valid load offset, and a zero-word commit reduces to the original arena.
The connection between the AnTT memory function and the Python list slice
is a modeling assumption. This fixture does not establish production
compiler lowering or allocator behavior.

Run from the Mixie root with the sibling Rattle build available.

```sh
mkdir -p out/expanded/temp
PATH="$PWD/../rattle/antt/target/release:$PATH" \
  TMPDIR="$PWD/out/expanded/temp" python3 -B mir/sol/bootstrap/abi/check.py
```

The runner compares whole arenas, checks shared cases against the
reference evaluator, and replays four axiom-free claims in both stock
AnTT kernels. The wide Frog fixture uses the complete-route oracle and
checks the existing convention of returning the low word and emitting
the high word for a minimum cost of 2⁶⁴.
