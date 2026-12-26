# Checksum offsets

`offsets.generate(probe, table)` takes a fresh probe directory and the
InstrTable project root. It returns the source for `InstrTable.FastOffsets`.

The generator reads the recurrence, record update and checksum wrapper from
`Checksum.antt`. It extracts the stride, lane names, updater names, and each
literal read index. It checks that every fixed-width read fits inside the
stride, then uses stock `antt nf` on the real reads with symbolic byte
binders and an open list tail. Only tail-independent natural-number
expressions in the supported syntax are emitted.

The generated `walk` matches one stride of the list and recurses on the
shared tail after updating all lanes. Zero counts and short lists use
`lanes`. The recursive `walk-law` covers every count, initial state and list,
including inputs with too few bytes for their count. `full-blocks-law` applies
the checksum wrapper to this equality.

This is a bounded extractor for the checksum definition shape in this
project. It accepts strides from 1 to 64 and up to 16 lane assignments.
The supported syntax uses the existing take/drop and little-endian definition
shape with literal widths and spacing. Run the tests from the checkout root
with stock `antt` and `antt-core` on PATH.

```sh
PYTHONPATH=mir/sol/bootstrap/reuse:mir/sol/bootstrap/derive \
  python3 mir/sol/bootstrap/derive/test_offsets.py -v
```

The tests replay both generated laws under both stock kernels for the real
checksum and a renamed variant with a 24-byte stride, four-byte reads and
different lane offsets. They also check rejection of a wrong generated lane,
a read across the block boundary and a wrapper divisor that disagrees with
the recurrence.
