# Source bootstrap and verifier measurements

The [roadmap](../../SOURCE_BOOTSTRAP.md) tracks two experiments. Can an
ordinary Rattle specializer process its own source after lowering? Which
parts of checking the resulting evidence cost enough to optimize?

## Run the first wave

Use the [pinned Rattle toolchain](../../WORKFLOW.md) and its sibling
checkout. From the repository root on Linux, run

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir -p out/expanded/temp
export TMPDIR="$PWD/out/expanded/temp"
make -C mir source-bootstrap
python3 -B mir/sol/bootstrap/corpus/replay.py
```

The Make target regenerates the source experiments and the ABI proofs.
The second command checks the small verifier controls. Large certificate
replays require separate artifacts and are opt-in.

| Issue | What to inspect |
| --- | --- |
| RIV-91 | [Inventory](inventory/README.md) runs eight shared cases through an ordinary Rattle interpreter. Its linked code uses 58 operation kinds, with 18 remaining lowering gaps. |
| RIV-92 | [Importer](linked/README.md) resolves direct calls across crates. The [independent reader](crosscheck/README.md) checks symbol identities and replays trimmed crates. |
| RIV-93 | [Arena](abi/README.md) tests transactional writes. Four AnTT claims cover the model's address bounds and preservation properties. |
| RIV-94 | [Reference semantics](semantics/README.md) defines program images, requests, evaluation and typed failures. |
| RIV-104 | [Projection control](projection/README.md) tests expected residual behavior for three programs. A Python generator extracts the static arms. The compiled Rattle specializer must still reproduce these results. |
| RIV-95 | [Corpus](corpus/README.md) pins judgments, artifact digests and an evaluation holdout. |
| RIV-96 | [Phase measurements](phases/README.md) record three paired stock trials and separate timing probes. |
| RIV-97 | [Closure](closure/README.md) replays the optimizer certificate after removing unreachable whole modules. |

## Next decisions

Use the inventory to drive executable lowering, then run the same cases
through the lowered interpreter. Keep the reference evaluator independent.
Check the compiled specializer against the projection control before
claiming a first projection. Native diagnostic builds use `--unproved`.

Whole-module pruning removes only 48 of 126,465 checked items. Profile
live kernel work on the tuning set before choosing a specialization.
Keep the holdout out of the selection process and require both kernels
to agree on judgments as well as refusal categories.
