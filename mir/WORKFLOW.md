# From a clean checkout to a checked optimizer result

Use x86-64 Linux, Git, Make, GCC with libc headers, Python 3.10 or later,
rustup and Chez Scheme. The runner uses Python's standard library. The
two repositories must be siblings. The [mounts](antt-project.json)
resolve relative to this directory. Use a path without spaces.

## Set up

Start in an empty directory. Install the system packages first. On Debian
13 they include `git build-essential python3 chezscheme`. With rustup on
PATH, the pinned AnTT tree selects `nightly-2026-08-15` automatically.
The first build needs access to Rust toolchains and locked Cargo sources
unless both are already cached. Leave `CARGO_TARGET_DIR` unset.

```sh
git clone --branch codex/verified-mixie https://github.com/rain-1/mixie.git mixie
git clone https://github.com/anthropics/rattle.git rattle
git -C rattle checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
cd mixie
git rev-parse HEAD
make -C mir tools
make -C mir doctor
```

Record the Mixie commit. To replay a particular run, check out that
commit before building. The branch moves. The doctor checks the Rattle
revision and clean tree, mounts, tool paths, fixture freshness and a
Scheme evaluation of Paths(2,3). It does not check the proofs.

If you lack a system Chez installation, these commands install a local
copy on Debian 13 amd64. Run them from the Mixie root before `doctor`.

```sh
mkdir -p .tools/chez
(cd .tools && apt download chezscheme && dpkg-deb -x chezscheme_*_amd64.deb chez)
```

## Work one example

```sh
make -C mir ten-check CASE=paths
make -C mir ten-dp CASE=paths
```

1. Read [paths.mir](ten/paths.mir). Its two recursive calls reduce one
   coordinate each. [TenGrid](src/TenGrid.antt) connects the result to
   the number of walks. The public bound is a sum of coordinates at most 40.
2. [DP](src/DP.antt) recognizes the dependencies and emits a rolling row.
   [DPProof](src/DPProof.antt) checks the exact proposal.
   [DPInstall](src/DPInstall.antt) requires a recognized source with a
   proof. [DPTen](src/DPTen.antt) transfers the original contract.
3. Inspect `out/ten-dp/single/paths/src/Lib.antt`, `paths/optimized.mir`
   and `report.json` under that run directory. The shared input (8,8)
   returns 12,870. The interpreter counts 180,170 → 550 MIR statements.
   The report separates kernel conclusions from observations and elapsed
   pipeline time. The kernels check MIR with native nat, char and string
   extensions. GCC output and timing are outside the theorem.

For a new challenge follow [the manifest guide](ten/README.md#change-a-shared-example).
Keep the MIR input, independent specification, overflow premises,
execution proofs and authorization under version control. Review the
generated region of [TenExamples](src/TenExamples.antt) after running
`make -C mir ten-examples`. The historical Scheme functions in
`challenges/` and `examples/` are independent test oracles. Keep
`out/`, `.tools/` and generated web copies out of the proof inputs.

## Production Paths

For the [source-to-row demonstration](sol/paths-pipeline/README.md), use
the same pinned sibling checkout and a production compiler from its
[bootstrap](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source).
The bootstrap generates the call table under `rattle/build/call-table`
in that repository. The AnTT tools alone cannot produce a source verdict.

```sh
RATTLE_BIN="$PWD/../rattle/rattle/build/rattle" make -C mir paths-pipeline
```

If you copied the matching binary to the ignored local tools directory,
use `RATTLE_BIN="$PWD/.tools/rattle" make -C mir paths-pipeline`.
The compiler proves the source contract. The two kernels check the link
from the actual production quotation through the adapter to the installed
table. The separate execution comparisons test the exported artifact.

## Check the suite

Run **`make -C mir reproduce`** from the Mixie root. It builds both tools,
runs the doctor and then runs these stages in order, without a case filter.

| Stage | What to look for |
|---|---|
| `ten-check` | Fast edit loop. Reuses `out/ten-check/cache` on trust. |
| `ten` and `ten-dp` | Fresh replay with both kernels, mutation tests, native comparisons. Inspect `out/{ten,ten-dp}/report.json` for `passed` and the named claims. |
| [`passes`](PASSES.md) | Check the composed Paths theorem, frontend ABI probe and four negative tests. Inspect `out/passes/proofs.txt`. |
| `verify` | Fresh check of the full AnTT project, independent kernel replay and executable regressions including Rust harnesses. |
| `audit` | Temporary edits, rejection and recovery, timings and logs in `out/audit/`. See [the audit](AUDIT.md). |

Run separate research tracks when their implementations change.
[Combined](COMBINED.md) uses `make -C mir combined` for optimizer
self-application. [Packed projections](PROJECTIONS.md) uses
`make -C mir projections-test` for the Futamura chain.
[Bootstrap](BOOTSTRAP.md) uses `make -C mir bootstrap-test` for the
packed evaluator. See [the native stack](STACK.md) for ELF verification.

## Diagnose and record

* For a missing sibling or wrong pin, inspect `git -C ../rattle status -sb`
  and `git -C ../rattle rev-parse HEAD`. Preserve any local work.
* For missing tools, check `(cd ../rattle/antt && rustup show)`, build
  with `make -C mir tools` and rerun `doctor`. The Makefile sets PATH.
* A stale fixture means the manifest and generated proof text differ.
  Review the manifest before regenerating. A type mismatch after regeneration
  can indicate an incorrect expected answer.
* A failure at `source-<name>` points to input identity. At `exact-<name>`
  compare the printed table with the proposal. Intentional mutation tests
  print “Rejected a mutation” on success. Never cite a cached check or
  incomplete report as release evidence.
* In the Linear issue's result section, record both Git revisions, commands,
  which claims and mutations passed, sample counts, observed work and
  remaining trust assumptions. Separate author time from checker latency.
  Link the checked-in proof files and name any manually authorized source.

## Production source regressions

With the production compiler and stock core available, run
`make -C mir source-ports` for the [original ten source workloads](sol/ports/README.md).
Run `make -C mir nonadjacent-slice` for the [interior-slice oracle](sol/nonadjacent-oracle/README.md)
and [installed scan proof](sol/nonadjacent-proof/README.md). The oracle also
replays the production Nonadjacent export. Run `make -C mir nonadjacent-theorem`
to check the [annotated library](sol/nonadjacent-source/README.md) against
stock core contracts and reject a changed return expression.
To check a specific Paths export
through the bootstrap backend, follow the [native replay](sol/paths-native/README.md).

## Expanded optimizer and checker experiments

| Command | Evidence |
| --- | --- |
| `make -C mir dp-producers` | Physical readback and refusal proofs for [reverse scans](sol/window-producer/README.md) and [rolling rows](sol/row-producer/README.md) |
| `make -C mir expanded-self` | [Self-application](sol/expanded/README.md), reusable optimizer and ten decoded client installations |
| `make -C mir expanded-projections` | [Packed compiler generation](sol/expanded-projections/README.md) with [four checked calls](sol/projection-chain/README.md) and a stateful Words client |
| `make -C mir checker-trace` | [rustc MIR trace](sol/checker-trace/README.md), original kernel comparisons and [two-word agreement](sol/checker-proof/README.md) |
