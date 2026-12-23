# Stock AnTT proof corpus v1

The tuning manifest covers the direct checker's closed dependent judgments, Frog production source contracts, the Strides rolling theorem and typed verdict, the complete exported optimizer certificate, and the ten-client expanded optimizer's self-application. The manifests pin the exact term text or artifact directory contents, checker arguments, exit status, diagnostic category, item counts where recorded, and axiom-free claims.

Use the stock toolchain pinned in the [MIR workflow](../../../WORKFLOW.md). The release `antt-core` used for the controls had SHA-256 `e1fddd9ab23163e8a35fa482f68299d50a880d64c9c90d61f548045730f10f31`.

From the repository root:

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir -p out/expanded/temp
export TMPDIR="$PWD/out/expanded/temp"

python3 -B mir/sol/bootstrap/corpus/replay.py
python3 -B mir/sol/bootstrap/corpus/replay.py --certificates
```

Omit `--certificates` for the self-contained controls. A control's valid sibling and type-error sibling have the same declaration and signature with a changed proof body. The malformed input damages the same declaration. The resource case retries the valid text under a one-step limit, which exhausts the stock checker during built-in admission. It measures resource refusal classification. The workload-specific controls cover dependent propositions, row indices, composed passes, and application of a rebuilt optimizer. The large artifacts supply the representative valid replay workloads. Their companion errors live in the compact core text, so a refusal does not require checking hundreds of megabytes to reach a modified declaration.

The stock checker requires exit 0 with `passed`, exit 1 with `TypeMismatch:` or `Parse:`, or exit 3 with `ResourceLimit:`. The controls run each kernel independently. Artifact checks require the named axiom-free declarations as well as overall success. Every command is printed before execution. Use `--workload` more than once to select workloads and `--checker /absolute/path/to/antt-core` to test another build.

## Artifact provenance

The artifact caches under `out/` are generated data. Keep the referenced run directories when transferring the corpus. A directory digest hashes each sorted relative `.oantt` path followed by a NUL and that file's SHA-256 digest in binary form. Every input cache is checked before invoking the checker. A rebuilt cache with changed bytes requires a new corpus version.

On another machine, pass `--artifact-root /path/to/corpus-data` when the saved
directories preserve the manifest layout beneath that root. For different
directory names, pass `--artifact-map /path/to/map.json`. Its keys are input
paths copied from the manifest and its values are the relocated directory
paths. Absolute values work directly. Relative values resolve against
`--artifact-root`, which defaults to the Mixie root. For example:

```json
{
  "out/d3-closure-mECkyQ/fresh": "/srv/proof-corpus/optimizer-v1"
}
```

| Workload | Producer | Stock expectation |
|---|---|---|
| Direct checker | Closed judgments from [the dependent suite](../../../test_dependent.py), with its nested-index cases reserved for holdout | Exact valid, type-error, malformed, and resource outcomes in the manifest |
| Source contracts | `python3 -B mir/sol/challenges/frog/prove.py --work-dir out/expanded/temp/frog-theorem-uvqhjfxx` | 259,677 checked items, five axiom-free named conclusions |
| Rolling proofs | Strides production proof and typed verdict from [the rolling driver](../../challenges/rolling/check.py), using `strides --production --work-dir out/expanded/temp/rolling-wire-strides` | 58,235 checked items, two axiom-free named conclusions |
| Full optimizer | [Portable exported optimizer certificate](../../next/certificate/README.md), elaborated into a fresh shared cache as in the [closure replay](../closure/README.md) | Both stock kernels accepted the clean cache with nine named axiom-free conclusions. |
| Self-application | `make -C mir expanded-self`. The driver prints the retained output directory. | 15,320 checked items and the exact named axiom-free conclusions from the archived stock log |

Use the corresponding producer in a fresh directory to regenerate any
missing cache. Point the runner at the new location using the map. The
holdout's production rolling cache uses the same rolling driver with
`climbing --production`. The nested-index portion of the direct suite
already has its input text in the manifest, so it needs no generated files.

The rolling manifest pins the original `rolling.verdict.mir.cache`, which is produced by the verdict stage of the rolling driver. Source-contract, rolling, and self-application item counts come from the stock logs identified in the manifest. The optimizer cache uses its own large step limit.

## Holdout

The separate holdout reserves the nested-index direct judgments and a different production rolling theorem and typed verdict. It is absent from the default replay and covered by the SHA-256 commitment in `holdout-v1.sha256`. Treat the manifest and its artifacts as evaluation inputs. Freeze candidate binaries and measurement settings before opening it. The commitment detects edits and the explicit option limits accidental use. Access control is the responsibility of the person running the evaluation.

```sh
python3 -B mir/sol/bootstrap/corpus/replay.py --holdout --certificates
```

Stock verification for v1 reproduced all tuning controls, all holdout
controls, and the Strides, full optimizer and self-application artifact judgments.
The Frog and Climbing item counts and axiom-free expectations are retained
from their earlier stock runs.
