# AnTT verification profile

The workload is the [two-word literal-check agreement proof](../../checker-proof/README.md), including the checked-in model translated from compiler MIR. It proves agreement for arbitrary unsigned input pairs and checks the refusal result and code. Run from the Mixie root with the sibling Rattle checkout's release `antt` and `antt-core` binaries.

```sh
python3 mir/sol/next/profile/check.py
```

Use `--antt-root` to point to a different AnTT checkout, or `--runs` to change the number of samples per variant. Both variants use temporary copies of the proof project and mounted AnTT libraries. Each sample gets a fresh artifact cache and the execution order alternates. The cache is cold for AnTT artifacts. The operating system's file cache may be warm. File reporting is serial and subsequent commands use one worker.

## Measurements

Three samples per variant on a shared Linux host, with concurrent work. Values are wall-clock medians in milliseconds unless marked otherwise. AnTT 0.0.0 reported build `src-fb299996f3753ecd6075a4abf57dbdedb2b2803b0b095ffe10b724ccaa2bc976.bid-aacf316e2c97da4ef065355d7d10156cb7718ec1`. The table is a local observation and the driver reports each sample so variation is visible.

| Measurement | Baseline | Narrow import |
| --- | ---: | ---: |
| Cold surface report | 2,781.23 | 945.81 |
| Lib elaboration counter | 6.76 | 4.94 |
| Lib kernel counter | 3.96 | 2.95 |
| Lib kernel steps | 322 | 322 |
| Artifact materialization | 110.92 | 80.89 |
| Proved kernel artifact replay | 280.02 | 146.49 |
| New kernel artifact replay | 241.19 | 138.49 |
| Items per kernel replay | 3,654 | 1,513 |

The cold report covers source loading, transitive dependency processing, elaboration, verification, cache writes, and report production. Its Lib counters isolate the target module's reported elaboration and kernel work. The next invocation materializes the proof artifact for replay. Each replay launches `antt-core` directly on the artifact set, so its time includes process startup, artifact loading and decoding, kernel admission, and summary output. MIR extraction, Rust compilation, and code generation precede this workload.

Within Lib, `branches` accounts for 105 of 322 kernel steps. The four exported agreement claims together account for 95. Identical Lib kernel step counts and the drop of 2,141 checked items per replay point to the dependency closure as the optimization target. The timings do not establish a per-item kernel speedup.

## Selected optimization and correctness check

Expose `std.List.Defs` as a public module in the AnTT standard library and import `List`, `[]`, and `∷` directly from it in the Mixie checker proof. The broader `std.List` module re-exports these names and pulls additional list development into the cold report and artifact replay. The driver applies the two edits to temporary copies only. The library visibility change would require an upstream AnTT change before the proof can use the import in its normal source tree.

The regression check requires a fresh kernel admission for every target declaration and equal compiled interface and body hashes for all Lib declarations across variants. It also replays `agreement`, `success-iff`, `refusal-on-false`, and `unsigned-agreement` with both standalone kernels and requires zero axioms for each claim. Both variants use the project's existing native natural-number extension. The [full proof driver](../../checker-proof/check.py) remains the entry point for regenerating and comparing the upstream MIR translations.
