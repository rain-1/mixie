# Link the emitted verifier plan

After the [direct control build](../../../DIRECT.md), run
`make -C mir source-checker` in the [bootstrap environment](../README.md).
The pinned rustc toolchain, rustc-dev and an offline Cargo cache are
required. Each run creates a fresh directory under `out/link3-*` and
writes its work path to `out/sw3/linked.txt` only after successful checks.

The [bridge](../bridge/README.md) runs S1 on typed site projections.
[build.py](build.py) recomputes those projections and checks the stored
plan before embedding it in a copy of the direct rustc provider. The
provider looks up caller, block and edit kind to select a successor or
callee from the plan. It independently checks the target against the
mode argument, leaving the original dynamic path for unknown modes.
Versions inherit already redirected literal calls from their base body.
The provider still owns item identities, ABI validation and cloning.
After linking, a fresh comparison of the compiler dumps must reproduce
the same plan. Both binaries run all compact tuning controls. The
[edge replay](../edgeproof/README.md) documents the proof scope.

Run [the reachability check](../reach/README.md) with permission to
trace the checker process. The local run passed 9 positive and 28
negative judgments, replayed 11,633 cached items, and hit both specialized
normalizers during a successful proof check. That cache is distinct from
the fresh 22,784-item proof replay for the generated edits.

## Timing

Run `python3 -B mir/sol/bootstrap/linker/compare.py` from the repository
root with the frozen self-application tuning artifacts present. The
script rotates the execution order of stock, S1-linked and direct builds
over three trials, checks each named conclusion and compares complete
judgment fingerprints. Stock and generated binaries come from the same
isolated build. Direct is an earlier independent comparator. These
are the optimized Cargo development builds used by the direct experiment.
Use only within-run comparisons. The [scratch-buffer experiment](../speed/WAITING.md)
uses separate release binaries.

The test does not measure full-corpus performance, peak memory or
amortization. Stock remains the default. The holdout is reserved for
the full evaluation.

[Recorded samples](samples.jsonl) used CPU 5 and a single proved-kernel
worker. All nine replays of 15,320 items gave identical judgments.

| Build | Median seconds | Range in seconds |
| --- | ---: | ---: |
| Stock | 6.159 | 5.750–20.843 |
| S1-linked | 6.307 | 6.247–8.288 |
| Direct | 5.995 | 5.917–6.091 |

The first stock sample overlapped other checks. These data establish
functional agreement on the workload and give no evidence for promoting
the generated build on performance grounds.
