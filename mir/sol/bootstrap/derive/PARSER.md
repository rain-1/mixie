# Deriving batched byte spans

`parser_batch.generate(probe, table, width)` reads `table/src/Bytes.antt` and
returns AnTT source for `InstrTable.FastTake`. The table path is the project
root. Widths 2 through 16 are supported.

The recognizer requires the three structural `take` clauses. The zero clause
returns the empty prefix and preserves the cursor and tail. The empty-input
clause carries an error constructor. The recursive clause consumes a
successor and a list cell, advances the cursor by a positive literal or
`suc`, and prepends the byte to the successful result. Unsupported clause
shapes raise `ValueError`. The stock normalizer evaluates a prefix with an
open cursor, open bytes, and open tail. Its output confirms the prefix order
and supplies the cursor expression for the batched recursive call.

A full block uses one result match to prepend the bytes. Short lengths and
short inputs call the original `take`, retaining its error. The generated
induction uses congruence on the smaller result and a two-case lemma that
equates the fused prepend with the original sequence of binds.
`packed-region` uses the original region continuation, including the
trailing-input error and the positions it reports. Its proof follows by
congruence from `batch-law`. Both equalities quantify over arbitrary lengths,
start positions, and input lists.

From the build-server checkout with `antt` and `antt-core` on PATH, run:

```sh
PYTHONPATH=mir/sol/bootstrap/reuse:mir/sol/bootstrap/derive \
  python3 -m unittest -v test_parser_batch
```

The tests elaborate the generated source and audit both laws with both
core kernels. They cover the stock parser, alternate cursor advances and
failure constructors, the stock fallback, malformed inputs to the
recognizer, and width bounds.
