# AnTT verifier phase baseline

Run from the Mixie root with Python 3.11+ on Linux and the sibling Rattle checkout's release binaries.

```sh
mkdir -p out/expanded/temp
TMPDIR="$PWD/out/expanded/temp" python3 -B mir/sol/bootstrap/phases/check.py > phases.jsonl
```

Use `--antt-root` for another AnTT checkout and `--pairs` for more paired trials. The driver snapshots the two binaries, proof sources, project configuration and mounted libraries. It records SHA-256 digests and verifies the input snapshot at the end. The workload is the [two-word literal-check agreement proof](../../checker-proof/README.md), using its checked-in MIR model and existing `nat` extension. The [earlier optimization experiment](../../next/profile/README.md) uses the same proof.

Each A/A arm runs the same commands serially with one worker. A/B order alternates across pairs. Every arm has a fresh AnTT artifact cache for the cold surface report and immediately repeats the report with that cache warm. A separate cache pair serves the import-only probe. The warm checks verify cache reuse. The driver requires stable proof interface and body hashes, byte-identical module artifacts across arms, and acceptance of all four agreement claims with zero axioms by each standalone kernel. Cold refers to AnTT's artifact cache. The operating system's file cache, CPU scheduling and frequency remain uncontrolled.

| Phase | What the sample measures |
| --- | --- |
| Cold and warm surface report | End-to-end process wall time and peak RSS. The same report yields Lib-only elaboration and kernel microseconds, elaboration/kernel/generated steps, metavariable counts, and peak and charged task-store bytes. |
| Cold and warm dependencies | The report command over a copy of Lib's import header with its declaration body removed. The probe verifies the dependency module count and whether those modules were loaded from cache. Cold includes building dependencies. Warm includes cache reads, validation and admission. Both include process setup and report generation. |
| Artifact materialization | One-worker project check with the surface report's populated cache, writing artifacts needed for replay. |
| Artifact inspection | One-worker `antt print --json` over the module artifacts, including file reads, artifact decoding for inspection, JSON serialization and output. |
| Proved and new replay | Standalone kernel process wall time, peak RSS and checked item count. This invocation includes startup, input discovery, file reads, decoding, kernel admission and claim output. |

Lib's kernel time measures surface admission. The standalone kernels expose checked item counts through this CLI. Their step counts and allocation counts are unavailable for this artifact replay. The surface report's peak and charged byte counters describe per-task store memory. Warm report steps and task-store peaks can include recorded counters for reused declarations, so they do not measure newly executed work. The runner obtains per-process peak RSS from Linux `wait4`, in KiB. RSS includes runtime and materialized inputs. Treat the two probes as separate workloads. Subtracting them from other rows would mix different execution paths and give a misleading kernel-only or dependency-only time.

Each JSONL run contains one input record, the samples in actual execution order, and a summary with each arm's median and range, plus median and maximum absolute A/B differences across paired trials. The paired differences provide an empirical noise floor for this workload on this host. They do not give a confidence interval or a speedup threshold for other workloads.

## Local observation

Three A/A pairs on a shared Linux host. The full environment fingerprint, raw
measurements and per-metric ranges are in [samples.jsonl](samples.jsonl). Each
cold Lib report returned 322 kernel steps. The warm dependency probe loaded all
37 dependency modules from cache. Each standalone kernel checked 3,654 items
per invocation.

| Phase | A median ms | B median ms | Paired absolute difference median ms | Paired absolute difference max ms |
| --- | ---: | ---: | ---: | ---: |
| Surface cold | 4608.9 | 5685.3 | 1150.7 | 1578.2 |
| Surface warm | 193.5 | 184.3 | 77.8 | 92.9 |
| Dependencies cold | 4595.3 | 3518.6 | 2688.1 | 3079.8 |
| Dependencies warm | 234.7 | 128.5 | 39.3 | 106.2 |
| Materialize | 214.1 | 194.9 | 59.9 | 66.7 |
| Artifact inspection | 142.7 | 158.6 | 35.3 | 81.8 |
| Replay proved | 455.4 | 344.2 | 145.3 | 148.3 |
| Replay new | 392.5 | 286.6 | 155.4 | 416.6 |
