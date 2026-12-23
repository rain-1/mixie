# Borrowed-slice frontend admission

The probe embeds the original [Spaced](../spaced/spaced.rt) and
[Frog Energy](../frog/frog.rt) sources verbatim in individual client
crates. It uses the pinned Rattle reference frontend at
`3237c1496bb7566637d2bacf51c67d8c984d4e56`, with the shared
[empty-core probe](../../frontend/Probe.antt.in). The probe calls
`Mixer.MIRFront.recover` on each emitted function only if the
reference frontend successfully compiles the crate.

| Source | Empty-core reference frontend | Words recovery |
| --- | --- | --- |
| `spaced.rt` | `invalid "no such method"` | Unreached |
| `frog.rt` | `invalid "no such method"` | Unreached |

Both sources use `slice.len()`. The production
`rattle/library/core/src/slice.rt` supplies this method for a shared
slice, as well as the checked indexing operations. The reference
diagnostic supplies no source position or method name.

Run from the Mixie root with the pinned sibling Rattle tools built.

```sh
python3 -B mir/sol/challenges/slices/check.py
```

The runner writes the two normal forms and `admission.json`, with source
SHA-256 hashes, under `out/sol/slices/reference-*`. It records the
observed outcomes and treats tool failures as errors.

## Production Rattle and the Mixie bridge

In a separate run, production Rattle built the core interface and emitted
`spaced.mir` from the unchanged Spaced source. The production
[Frog runner](../frog/check.py) compiled and interpreted Frog against the
real core and matched Chez on all 21,845 exhaustive inputs and seven
explicit examples. The [Spaced runner](../spaced/check.py) includes source
theorem checking. The [Frog source proof](../frog/README.md#production-source-proof)
checks the rolling loop separately from this admission experiment.

To run recovery past the empty-core failure, Mixie needs a path that
supplies the slice library and resolves its method and indexing
dependencies, or imports the production compiler's linked MIR function
table with the relevant core definitions and stable call targets. Once
that table is available, admission also requires support for the borrowed
slice ABI, slice lengths and checked element accesses, source storage and
control flow, and the arithmetic and result widths, including Frog's
`u128` widening and additions.

[Words](../../../src/Words.antt) currently reconstructs all functions
with `[raw_pointer, word, word]` parameters and a word result.
[`MIRFront.Admitted`](../../../src/MIRFront.antt) requires validation
and equality between the reconstructed program and the input table.
Extending body recognition alone would leave the signature and linking
requirements open. The empty-core run leaves recovery of the production
table unmeasured.
