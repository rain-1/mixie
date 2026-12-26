# Direct generator input shapes

The fixtures copy the reviewed InstrTable sources and change one equation at a time.
The tests first require both generators to accept the reviewed inputs. They require
each unsupported mutation to raise a ValueError without invoking AnTT or creating
a probe project.

The parser cases cover the cursor, failure constructor, duplicate or overlapping
equations, and reused binders. The checksum cases cover slice behavior, block
bounds, read arithmetic, lane updates, and clause counts for definitions used by
the direct path. They verify the source recognizers. Kernel proofs for generated
output are exercised by the existing derive integration tests.

From the bootstrap directory, run the tests against the integrated checkout.

```sh
integrated="$ROOT/mixie/mir/sol/bootstrap"
PYTHONPATH="$integrated/derive:$integrated/reuse:$integrated" \
    python3 modular/probes/test_shapes.py
```

The initial recognizers accepted appended region clauses, repeated and overlapping
checksum clauses, and certain repeated binders. The tests expect strict refusal
of these shapes and serve as regression cases for the integrated recognizers.
