# Nonadjacent subset oracle

Run from the Mixie root with Python 3.10+, Chez Scheme, and the production
Rattle setup documented in [nonadjacent-source](../nonadjacent-source/README.md).

```sh
python3 -B mir/sol/nonadjacent-oracle/check.py
```

The Python oracle enumerates subsets of positions, discards every subset
containing an adjacent pair, and takes the largest sum. The empty subset
is included. The test compares against the original Scheme implementation
for every length-zero through length-four list over `{0, 1, 3}` and four
additional cases that exercise the u64 limit.

For each of the 124 representable cases, a generated Rattle caller places
the weights between nonzero sentinels and borrows an interior subslice
starting at offset two. The caller passes that slice to the exported
`nonadjacent` library function and compares the return value to the Python
oracle. This includes offset empty and singleton slices. A separate caller
passes the overflowing case through the same slice construction and checks
that Rattle's interpreter reports `Overflow` in the exported function.
Python and Scheme both compute the exact mathematical value for this case.

The driver prints the artifact directory, under `out/sol/nonadjacent-oracle/`
by default. It contains the generated callers, their MIR and interpreter
outcomes, and `oracle.json` with the comparison counts. These checks cover
bounded execution through production Rattle MIR and Chez Scheme.
