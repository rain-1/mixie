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

Run `make -C mir challenge-slices` from the repository root.
Both library drivers use production core and replay their source theorems
with both kernels before calling [the bridge](bridge.py). Each driver
prints the work directory. Its `mixie-*` subdirectory contains the adapted
program, proof artifacts, native residual and JSON report. To reuse a
core build, pass `--work-dir PATH --mixie` to the corresponding
`spaced/check.py` or `frog/prove.py` with the pinned tools on PATH.
Use separate directories for the two projects.

[Extraction](production.py) checks the source definitions, generated
contract linkage, unique axiom-free theorem reports and successful replay
markers. Only a fresh kernel replay establishes the transcript's provenance.
Dispatch checks the full quoted function digest for Spaced or both
Frog Energy and its gap helper. A changed function fails closed. This
supports these exact programs. General slice translation, linked core
imports and a proof of equivalence to the arena templates remain open.

| Template | Arena convention | Scheme checks after Mixie | Image words |
| --- | --- | ---: | ---: |
| [Spaced](donations.py) | All 65,536 words available for input | 1,096 | 137 |
| [Frog](wide.py) | Word 65,535 holds the result's high half | 27,314 | 388 |

The wrapper validates start and length before native execution. Spaced
checks every candidate sum for overflow in a separate linear scan.
Frog computes a low word and a high word with explicit carries and
lexicographic comparisons. The wrapper joins the words into a single
integer. The last arena word is reserved even for an empty Frog input.
Call through `bridge.invoke` to enforce the domain and handle wide results.

The same native importer and analyzer process both generated programs.
Dual-kernel replay checks admission, imported code, optimization, layout
and export for each arena program. The Python dispatch and adapters are
trusted. These checks do not prove the translation from a borrowed slice.

Run `make -C mir challenge-tests` for regression tests. Set
`SPACED_KERNEL_LISTING` and `FROG_KERNEL_LISTING` to absolute paths to the
respective `kernels.txt` files to include the production mutation tests.
