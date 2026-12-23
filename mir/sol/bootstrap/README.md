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

## Run the second wave

With the same environment, run `make -C mir source-specializer`. This
includes the first-wave source checks. The [live profile](live/README.md)
uses separate disposable builds and the tuning artifacts.

| Issue | Result |
| --- | --- |
| RIV-98 | [Rattle worklist and recursive summaries](bta/README.md) with [13 local AnTT claims](facts/README.md). A mechanized worklist and recursive summary proof remains open. |
| RIV-99 | [Linked emitter](emitter/README.md) reserves recursive variants, reuses environments and keeps calls dynamic at capacity. |
| RIV-100 | [Native specialization](specialize/README.md) produced 13 residuals checked in 162 comparisons. [The certificate](certificate/README.md) covers the exact 82 words of the mode-9 result. Both kernels rejected two mutations. |
| RIV-101 | [Imported execution](lowering/README.md) exercised the 18 inventory gaps and matched all 13 native outputs. The independent [reconciliation program](unseen/README.md) exercises borrowed enum matching and two refusal paths. |
| RIV-102 | [Live probes](live/README.md) showed that eager reduction consumed 35.9% of diagnostic wall time on self-application and 11.2% on Strides. A mode-only optimization needs stronger evidence. |

## Next decisions

The source specializer consumes B1 requests. The importer executes its
compiler output on a separate Python machine. To specialize the specializer
itself, bridge those representations and run the resulting program with
dynamic program and fact inputs. Reserve the self-application claim for
a replay of the actual returned S1 and S2 images.

For the verifier, trace the eager force/reduce call graph and look for
work a specialized version could eliminate. Keep the stock checker as
the baseline and the holdout out of the selection process.
