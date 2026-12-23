# RIV-60 Sol pilot integration review

All four submissions pass. No submission changes are required.

## Revisions and replay

I reviewed the supplied snapshots together in the fresh `/tmp/mixie-sol/riv-60` worktree on `sol/riv-60`, at Mixie base `e6a7406220dac7537133667b02e68d68594a0752`. Each submission commit has that base as its sole parent and changes only its named directory. I matched all 24 archived files against the branch trees using Git blob hashes and executable bits. The supplied sibling `../rattle` was clean before and after the replay at `3237c1496bb7566637d2bacf51c67d8c984d4e56`. The replay used its prebuilt AnTT tools and the supplied local Chez.

| Submission | Reviewed commit | Snapshot |
| --- | --- | --- |
| RIV-56 | `7db7a856cd075b03a9d2b95b671da3ff1581780a` | `mir/sol/frog-spec/` (7 files) |
| RIV-57 | `d27fe6db4b430c8cfccee12bf8710f56eeae7cd8` | `mir/sol/frog-oracle/` (4 files) |
| RIV-58 | `b5514ea33ace98b1c87017461f52e654197c3e03` | `mir/sol/pass-tests/` (4 files) |
| RIV-59 | `929a3ba1c3c636db1372fe9af84d77868a2cd6e5` | `mir/sol/frontend/` (9 files) |

Commands ran from the Mixie worktree root. Timings are wall clock and some runs overlapped. AnTT proof replays used fresh caches and the pinned native nat, char and string extensions.

| Command | Result | Elapsed |
| --- | --- | ---: |
| `make -C mir doctor` | Passed pin, mounts, tool and fixture checks. Chez returned 10 for Paths(2,3). | 0.26 s |
| `bash mir/sol/frog-spec/replay.sh` | Passed both kernels, mutant rejection and four Scheme regressions. | 8.81 s |
| `python3 mir/sol/frog-oracle/check.py` | Passed all 21,852 comparisons and detected the one-step mutant. | 0.72 s |
| `python3 -B mir/sol/pass-tests/check.py` | Passed both kernels and rejected the wrong-law declaration. | 21.53 s |
| `python3 -B mir/sol/frontend/export.py` | Exported five MIR files and Words sidecars, and recorded one syntax refusal. | 29.00 s |
| `make -C mir passes` | Both kernels replayed 38 named declarations with empty axiom reports. The Paths frontend probe and all four targeted negative checks passed. | 39.80 s |
| `make -C mir verify` | Admitted 4,940 Mixer declarations, replayed 22,768 items with both kernels, and passed all eight regression scripts. | 69.01 s |

The first `verify` run took 46.52 s and stopped in `test_dependent.py` after both kernels passed. Cargo could not open `target/debug/.cargo-build-lock` on the read-only sibling mount. The same command passed with escalated write access to the pinned Cargo build. Local logs and supplemental replay scripts are under `out/sol/review/`. The frontend export is under `out/sol/frontend/run-fyfxyb5n/`. The shared pass signatures and dependency reports are in `out/passes/proofs.txt`.

## RIV-56 · Frog specification · Pass

`Route xs` defines complete routes independently of `energy`. The empty and singleton constructors supply the zero-cost base cases. Each other constructor advances one or two stones and requires a landing stone. Cost sums the absolute height differences. I compared the AnTT branches with the actual Scheme definition. `scheme-gap` connects Mixer’s gap to the maximum of the two natural differences, which agrees with the Scheme distance on natural heights.

`optimal : (xs : List ℕ) → IsMinimum xs (energy xs)` pairs a legal route with exactly the computed cost and a lower bound against every legal route. Its witness handles both choices, including ties. Both kernels replayed 10,162 items. All nine named claims reported `axioms: none`, and the four local modules had zero holes. The max-for-min mutant computes 50 on the worked example. The proved refutation uses the legal 30-cost route, and the added claim `wrong-sample-is-30` was the sole rejection, with `Path ℕ 50 30` expected and `Path ℕ 50 50` found. The four Chez smoke tests returned 0, 0, 30 and 0. The universal proof covers the AnTT recurrence over natural heights. Its correspondence to the Scheme source was reviewed by inspection and tested with Chez. MIR lowering remains follow-up work.

## RIV-57 · Independent route oracle · Pass

Python enumerates subsets of interior stones, validates jump lengths and computes costs directly. The Chez script evaluates the entry extracted from `challenges/arena/decisions.scm`. The exhaustive lengths 0–7 yielded 1, 4, 16, 64, 256, 1,024, 4,096 and 16,384 cases, with zero mismatches. Four explicit examples and three separate u64 boundary fixtures also passed. The one-step-only mutation changes one `min` site and disagreed on 19,328 exhaustive inputs. On `[0, 1, 0]` it costs 2 because it loses the legal two-step route of cost 0.

To repeat the integration cross-check with both Frog projects present, run `python3 -B mir/sol/cross-check.py` from the repository root. The original review script generated a scratch AnTT module importing `FrogSpec.Energy.energy`, checked it, and compared its normal forms with Python’s route minima and Chez’s actual results. All 11 inputs agreed in 9.58 s. Empty and singleton returned 0. The two-step witness and the equal-height ties returned 0. The positive tie returned 4, the descending case 9 and the worked example 30. The three boundary cases returned `2^64 − 1`, 2 and `2^64`, respectively. These comparisons test exact integer results and route enumeration. Fixed-width execution and overflow behavior remain outside their scope.

## RIV-58 · Delannoy pass composition · Pass

The chain uses `PassChain.after` to compose Delannoy DP with `PassEffects.simplify 3`. Both stages accept, and `final-table` equates the output with simplification of the accepted intermediate. `middle-installed` identifies that intermediate with the rolling-row table. Its only occupied slot is 0, so `middle-call-free` checks the whole installed table. `agreement` quantifies over every initial arena and natural `x,y` with `x + y ≤ 40`, and transports successful runs in both directions with identical return value and final memory. The law concerns successful returns in the original domain.

Requesting Paths DP on the Delannoy table declines at the first stage. The final-stage fixture admits the initial entry, then declines the actual call-free intermediate after successful Delannoy DP. Both chain results reduce to false acceptance and literal equality with the original table. A supplemental replay captured the 11 individual axiom reports, all empty, across 12,909 kernel items. The sole mutant rejection was `TypeMismatch` at `wrong-law`. The declaration asks for unrestricted `Effects` where `optimized.sound accepted` supplies bounded `Returns`. The submission adds a regression project and uses the existing shared pass laws.

## RIV-59 · Reference frontend MIR · Pass

I inspected the raw definitions and Words sidecars and matched the generated table to the submitted report. The table below counts locals from `variables`, excluding parameters. The storage counts list scopes, then `non_null` and `raw_pointer` locals.

| Function ID and name | Parameters → result | Locals | Storage | Operators | Call targets | First nested statement |
| --- | --- | ---: | --- | --- | --- | --- |
| 2 countdown | u64 → u64 | 25 | 4 / 8 / 1 | `eq`, `sub strict` | 2 | `with_storage 2` |
| 2 even | u64 → bool | 25 | 4 / 8 / 1 | `eq`, `sub strict` | 3 | `with_storage 2` |
| 3 odd | u64 → bool | 25 | 4 / 8 / 1 | `eq`, `sub strict` | 2 | `with_storage 2` |
| 2 factorial | u64 → u64 | 29 | 5 / 9 / 1 | `eq`, `sub strict`, `mul strict` | 2 | `with_storage 2` |
| 2 fibonacci | u64 → u64 | 36 | 7 / 11 / 1 | `lt`, `sub strict`, `add strict` | 2, 2 | `with_storage 2` |
| 2 gcd | u64, u64 → u64 | 29 | 6 / 10 / 1 | `eq`, `rem strict` | 2 | `with_storage 4` |

IDs are crate-local. All six Words probes returned false. The recognizer first declines the outer `block`, whose first nested statement is `with_storage` where its supported block pattern expects a loop. The malformed input reaches EOF with an open function body and produced the reference frontend’s `invalid "a syntax error"` refusal. With zero-exit AnTT stubs, the driver separately rejected missing MIR stdout, an empty accepted definition list and missing Words stdout. No stub attempt published a run.

These exports and refusals are computed observations from the pinned reference frontend. Source behavior and overflow proofs, Words support for the emitted form, and production-verifier quotation under RIV-33 remain open.
