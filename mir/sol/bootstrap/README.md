# Source bootstrap and verifier measurements

The [roadmap](../../SOURCE_BOOTSTRAP.md) tracks two experiments. Can an
ordinary Rattle specializer process its own source after lowering? Which
parts of checking the resulting evidence cost enough to optimize?

The [generated AnTT definitions experiment](derive/README.md) recovered
96% or more of the hand-directed replay savings in four comparisons.
Preparation costs kept the net gain below the adoption threshold.
See the [independent memory trial](derive/independent/README.md) for a
case where batching increased CPU time.

The [modular reuse experiment](modular/README.md) shares generated
definitions and checks the codec substitution proof in one graph.
That reduced CPU by 28.1% versus isolated preparation. Stock still
used less CPU across the measured development trace.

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

## Run the third wave

Run `make -C mir source-selfapply` to build the ordinary Rattle optimizer,
specialize its own linked control flow, and run the actual returned
images on further inputs. The first run records a local baseline. Later
runs verify it. Use `make -C mir source-bounds` to include the resource
checks. With the [direct control snapshots](../../DIRECT.md) available,
`make -C mir source-verified-plan` adds the typed graph and proof replay.
`make -C mir source-checker` also builds an isolated checker from that plan.

| Issue | Evidence |
| --- | --- |
| RIV-103 | [Self-application](selfapply/README.md) folded two policy tests. S1 and S2 matched byte for byte and 123 behavior checks passed. |
| RIV-104 | [First projection](first/README.md) through S1 eliminated 48 reachable opcode tests and kept two live input branches. |
| RIV-105 | [Typed export](typed/README.md) covered 44 original bodies and 118 output bodies. |
| RIV-107 | [Generated edits](bridge/README.md) reconstructed 24 jumps and 129 calls from residuals at typed sites. |
| RIV-109 | [Edge verification](edgeproof/README.md) replayed the matching typed and lockstep proofs in both stock kernels. |
| RIV-110 | [Checker build and timings](linker/README.md) and [runtime reachability](reach/README.md) passed their functional checks. Neither the linked plan nor the [scratch-buffer change](speed/WAITING.md) demonstrated a reliable speedup. |
| RIV-111 | [Manifest](binding/README.md) binds S0, S1 and S2. Portable bundling and downstream checker artifacts remain open. |
| RIV-112 | [Bounds](bounds/README.md) cover graph fuel, scratch and short-output cases. Full stack and host I/O guarantees remain open. |

## Fourth wave

[Second and third projections](futamura/README.md) bind actual images.
One frozen generator produces two compilers. Both match direct specialization
on six held-out programs. Run `make -C mir source-futamura` from the root
with the environment above, or replay the recorded graphs with
`python3 -B mir/sol/bootstrap/freeze/replay.py`.

The graph machine now materializes mutable arrays on first write. This
changes its source digest in existing third-wave manifests. Preserve any
prior local manifest before deliberately recording a new baseline with
`python3 -B mir/sol/bootstrap/binding/check.py --record`.

Open work includes instantiating the one-step correctness law for the
implementation, proving end-to-end resource bounds and extending the
portable bundle through the installed checker.

## Fifth wave

Run `make -C mir source-law` with the environment above. The
[checked specializer](checked5/README.md) publishes a fresh native result
only after both kernels verify its exact request, returned words and
behavior over all model inputs. The [concrete projection proofs](compose5/README.md)
cover the two compilers and six programs from the fourth wave.

| Linear | Evidence |
| --- | --- |
| RIV-116 | [B1 observation proofs](law5/README.md) and [packet certificates](checked5/Packet.antt) |
| RIV-117 | [Control simulation for the five closures](graphlaw5/README.md) |
| RIV-118 | [Template binding for arbitrary client words](templatelaw5/README.md) |
| RIV-119 | [Independent translation validator](validate5/translation.py) |
| RIV-120 | [Fresh build and stage provenance](bind5/README.md) |
| RIV-121 | [Second and third projection equations](compose5/README.md) |
| RIV-122 | [Packet edits and positive controls](adverse5/README.md) |
| RIV-123 | [Proof coverage audit](audit5/README.md) |

## Sixth wave

Use `make -C mir source-refinement` for the integrated replay, including
the [production Rattle checks](producer6/README.md). The [checked entry](checked5/README.md)
now derives the B1 execution law by induction from local instruction
checks (RIV-124). The [graph proof](graphlaw5/Entry.antt) executes the five
projection entries with arbitrary slices and shared callee effects (RIV-125).
The [proof audit](audit5/README.md) describes the producer obligations
left by these checks.

The new emitter changes the third-wave graph. If an earlier local
`out/sw3/stage-manifest.json` exists, archive it before rebuilding those
stages. The binding check rejects the old manifest after a source change.

## Seventh wave

The [RIV-126 specialization proof](producer7/README.md) covers successful
runs of the pinned lowered Rattle producer on word-only B1 interpreters
and the two self-application stages. It handles cyclic control flow and
proves the execution law without running a certificate search on the output.
The proof combines Z3 checks of production MIR, a written composition
argument and induction in both AnTT kernels. Source and native correspondence
are checked separately. For dependencies and replay instructions see
[`make -C mir source-producer`](producer7/README.md#replay).

## Producer proofs, verifier experiments and trust policy

Run these targets from the repository root with the toolchain above.
They are independent so the timing experiments and sealed evaluations
can stay separate from ordinary proof replay.

* `make -C mir source-wave8` checks the [theorem interface](theorem8/README.md)
  and five proof packages recovered from Grok's Mixie checkout. Start with
  the [instruction table](instrtable/README.md), then the
  [typed transitions](mirsem/README.md), [heap](heap/README.md),
  [core calls](corecalls/README.md) and [segment certificates](segcert/README.md).
  The interface binds the exact linked image to the decoder. Deriving
  the stable trace and publication facts for every producer run remains open.
* `make -C mir source-wave9` summarizes the [recorded profiles](profile9/README.md)
  and runs the public [holdout protocol](holdout9/corpus/README.md) checks.
  The profile guide describes how to collect fresh samples. The two
  reserved rounds require separate custody and stay sealed during replay.
* `make -C mir source-wave10` exercises the [trust policy](trust10/README.md)
  on synthetic candidates. Production verifier admission remains separate.

## Staging the existing AnTT evaluator

[`make -C mir source-stage-antt`](stageantt/README.md) applies the frozen
Mixie generator to the fast kernel's instruction dispatch. It checks guarded
paths in a scratch build and extracts native programs for three numeric loops
and the real `InstrTable.Bytes.to-le` writer. The guide separates the proof
of each AnTT recurrence from the tests of the generated Rust.

[`make -C mir source-reuse-antt`](reuse/README.md) compiles and proves two
AnTT specializations once. The instruction table, Theorem 8 and round trips
of five Rattle crates reuse the same objects. The guide compares full proof
replay with each specialization alone and both together in both stock kernels.
