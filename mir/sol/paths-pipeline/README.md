# Production Paths to rolling-row MIR

From the Mixie root, with the clean pinned sibling and the production
verifier from the [MIR workflow](../../WORKFLOW.md), run

```sh
RATTLE_BIN="$PWD/.tools/rattle" python3 -B mir/sol/paths-pipeline/check.py
```

Set `RATTLE_BIN` to the path of your pinned production verifier if it
lives elsewhere. The driver uses `.tools/rattle` when available and
otherwise inherits the [source driver's default](../paths-source/README.md).
Each run gets fresh caches and a temporary directory on disk under
`out/sol/paths-pipeline/production-*/`.

## Checked result

The command starts at [paths.rt](../paths-source/paths.rt). The source
driver runs the production verifier's `contracts`, `theorem` and
`verdict --mir`. The pipeline validates the production inputs through
the [adapter driver](../paths-adapter/check.py) and loads the original
verdict caches. Its [core bridge](Verdict.core.antt) instantiates the
pipeline with `Quoted-paths_source.code`, the verdict's Linux system
call table and the selected production function ID.

[The composition](src/Lib.antt) calls `Adapter.adapt`, passes the
certificate's exact arena input witness to `DPInstall.optimize`,
and uses `DPInstall.selected` to apply `DPLaw.grid` to the exact
installed table. `PassDP.agree` composes that law with
`Adapter.agreement`. The production bridge checks that the pipeline
returns the exported table, that its complete function record equals
the installed residual, and that `Preserves` holds on that export.

For every initial arena and natural `x,y` with `x + y ≤ 40`, both
programs have a successful replay returning the path count with the
original memory. Every successful replay of either program has that
result and memory, by the residual's uniqueness and the two-way replay
relation. The bound includes both axes and the origin. The residual
has a single call-free entry at slot 0 with the arena ABI
`raw_pointer, u64, u64 → u64`. Both coordinates are runtime
arguments. The row lives in locals.

## Replay evidence

- `production.txt` identifies the source run, whose directory holds the
  checked production contracts, theorem, binary verdict and quotations.
- `pipeline-kernels.txt` and `verdict-kernels.txt` report the named
  declarations checked by both kernels with empty axiom dependencies.
  The standalone pipeline has no axiom allowlist. Combined replay
  permits the two standard declarations present in the stock source
  caches, `Prim.Axiom.ac` and `Prim.Axiom.lem`. Both kernels use the
  pinned native nat, char and string extensions.
- `optimized.mir` is the exported table. The verifier checks the entire
  table after it is read back from that file, including its ABI and local
  layout. An independent run reads the same file and interprets its
  body using Mixie's structured MIR interpreter. It compares all 861
  admitted pairs, including 81 on the axes, against `math.comb(x+y, x)`
  and checks that every execution preserves a patterned arena.
- The [source mutation](src/Mutation.antt) changes the production
  quote's strict addition to strict multiplication, preserving its
  guards and recursive calls. Both kernels check that compilation
  returns `none` for the modified quote. Each rejects an attempted
  equality with the original successful result at
  `accepts-changed-recurrence` with `BoundaryMismatch`.
- A separate mutation changes the first wrapping addition in the
  exported row to multiplication. Each kernel rejects its proposed
  equality with the certified residual at `accepts-changed-residual`
  with `BoundaryMismatch`. The independent interpreter also rejects
  the changed result at `(1,1)`. The source driver separately tests the
  written contract by changing the first axis return from one to two.
- `report.json` records the successful run, its input revisions,
  binary, quotation and export SHA-256 digests, named claims and the
  interpreter results.

To run the independent comparison again, supply the artifact from your
successful run.

```sh
python3 -B mir/sol/paths-pipeline/execute.py \
  out/sol/paths-pipeline/production-<run-id>/optimized.mir
```

The formal result covers successful MIR replay with the canonical arena
block and the stated bound. Production parsing, lowering and contract
translation follow the [source proof's trust boundary](../paths-source/README.md#trust-boundary).
The binary verdict uses the production writer. The Python interpreter
exercises the exported MIR subset with word-array memory. Native code
generation, rewriting the production `main`, and resource equivalence
are outside the theorem.
