# Stock AnTT proof corpus v2

This extends the [v1 stock proof corpus](../../corpus/README.md) with generated
closed judgments and import-cache transitions. Each family has four proof units
per split. The two evaluation rounds reserve distinct generated units. The public
development split provides the same commands and scenario coverage for tuning.

| Family | Generator version | Valid judgment and mutation |
| --- | --- | --- |
| Dependent spines | 1 | A proof indexed by a neutral binary application spine. The changed body uses a proof with a different terminal variable in the same spine. |
| Beta indices | 1 | The written and inferred dependent indices agree after eliminating annotated identity redexes. The changed body supplies a different index. |
| Delta diamonds | 1 | Chains of named definitions give two routes to a common dependent index. The changed body removes the application that connects the index to that chain. |
| Import invalidation | 1 | An importing file checks with an empty cache, reuses both imported artifacts and declaration records when warm, and checks with the cache disabled. Changing the imported proof body at the same path must invalidate the previous verdict. Restoring its bytes must accept again. |

Each closed proof also has a malformed sibling and a one-step replay. The
malformed input retains the theorem signature and ends in an incomplete body.
The one-step control deliberately exercises refusal during builtin admission.
It measures status and diagnostic classification. Each kernel independently
must return exit 0 with the correct item count, `passed` and an axiom-free
`probe`, exit 1 with `TypeMismatch:` or `Parse:`, or exit 3 with
`ResourceLimit:`. The surface cases check the diagnostics and cache-hit
indicators emitted by `antt`. Every cache project has its own initially empty
cache, and candidate and stock runs have private caches.

## Verify the development split

From the repository root, use the toolchain pinned in the
[MIR workflow](../../../../WORKFLOW.md).

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir -p out/expanded/temp
export TMPDIR="$PWD/out/expanded/temp"
d=mir/sol/bootstrap/holdout9/corpus
python3 -B "$d/replay.py" development
python3 -B "$d/replay.py" negative-controls
python3 -B "$d/test_replay.py"
```

[The commitment](commitment.json) records the exact stock executables, generator
versions, generator and protocol file digests, each split's input and judgment
digest, its unit and check counts, and the individual development judgments.
[The generators](generate.py) start from proof-family-specific constructions;
they draw their choices from per-family, per-split, per-unit streams. The
custodian checks duplicate fingerprints over proof units across all three
splits. Whitespace and filesystem paths are immaterial to those fingerprints.
The check groups each closed proof with its mutated siblings, and checks each
cache project as a whole. Its test deliberately attempts to register the same
units twice. Family versions and the pinned stock file hashes are checked
before every development replay.
The lifecycle tests use synthetic stock results and temporary custody files.
They check the freeze, changes to inputs and judgments, rejection on mismatch,
and one-time opening in the original custody directory.

## Custody and rounds

The evaluator keeps the two private round files outside tracked sources with a
custodian who has no role in candidate development. This release's files are in
the ignored directory `out/holdout9-private/` (mode 0700). Before cleaning or
transferring the build tree, back up that directory and its opening receipts to
access-controlled evaluator storage, preserving its directory permissions. Keep
that backup out of the repository and developer-accessible storage. Each reserved split has
its own 256-bit seed and stock replay record. The evaluator logs one release
per round, in order, and retains the original directory and opening receipts.
The seal operation requires a new external directory and a new commitment
path. Use `replay.py --commitment /path/to/next-commitment.json seal /private/new-rounds`
to create a separately named corpus release before any candidate work for
that release.

Before releasing a round, the evaluator records the candidate source revision,
binary hashes, hardware, workload order, run commands, and this commitment hash
in a durable, time-stamped ledger. Put the candidate `antt` and `antt-core`
on PATH for both commands, keeping the original private directory in custody.

```sh
python3 -B "$d/replay.py" freeze round-1 /path/to/round-1.freeze.json
python3 -B "$d/replay.py" evaluate round-1 /path/to/round-1.freeze.json /private/custody/round-1.json
```

The evaluator verifies the frozen binaries and split commitment before
materializing the proofs, and consumes the original round before reading its
seed. A mismatch, premature access, reused input, or selection after seeing
results invalidates the round. The next candidate iteration uses round 2.
If a round is lost after opening, record the failure and use the next
unopened round only for a new preregistered evaluation. Candidate tuning may
use the development split and results from already consumed rounds. Reject any
round exposed to tuning through seed access, input copies, manual disclosure or
a shared cache. The ledger, operator separation and private filesystem custody
enforce this boundary. A commitment verifies bytes and the local opening
receipt prevents an accidental second opening in the original custody
directory.

Run the sealed replay only with reviewed candidate binaries in a controlled
environment. The runner invokes candidates with the evaluator's operating
system privileges and checks their exit status and selected output markers.
Keep frozen executables and their runtime dependencies in evaluator-controlled,
read-only storage throughout replay. To evaluate an untrusted executable,
use a separately reviewed isolation harness with a dedicated identity, no
access to custody or other rounds, and only the active case and its cache
available to the candidate. Keep the custody files and opening ledger under
the evaluator's identity. Enforce round ordering and one-time use across any
restored custody backups in the ledger.

## Predetermined measurement

[The machine-readable protocol](protocol.json) fixes the policy before
opening either round. Each unit, kernel and scenario is a measurement cell.
For the cache family, measure initialization from empty state, a warm replay,
a cache-disabled replay, the first check after the edit, and restoration.
Prepare each cache state using only that arm's preceding commands and keep
preparation outside the single-command timer. The warm state includes one
untimed successful check. The edit state includes that same warm preparation
and the file change. Restoration includes the warm preparation, edit and
expected rejection, and restoring the original bytes. Record elapsed wall
time and maximum process RSS for each invocation, along with status,
diagnostic class and cache evidence.

Run two discarded warmup pairs and 24 measured pairs per cell. Use the same
stock executable in both arms of the A/A noise run. Finish A/A before A/B.
Within each run alternate A-first and B-first, beginning with A-first. In A/B,
A is stock and B is the frozen candidate. Use the same isolated physical
core, fixed frequency policy, local filesystem and worker count for both
arms. Record model, microcode, affinity, frequency, turbo, SMT, kernel, RAM,
filesystem, toolchain, load, and thermal interruptions. There are no
post-hoc omissions or replacement pairs.

Use a 95% paired t interval for log ratios and exponentiate its endpoints.
A/A time intervals must fit inside 0.97 to 1.03 and peak RSS intervals inside
0.95 to 1.05 in every cell. If A/A fails, the whole round is invalid for
performance claims. A/B must preserve every stock judgment, and each cell's
upper bound must stay at or below 1.05 for elapsed time and 1.10 for peak RSS.
A time win requires an aggregate upper bound at or below 0.95. Give equal
weight to the four families and equal weight to all cells within each family.
Calculate the aggregate from each pair's weighted log ratios before forming
the interval. Publish each cell and the aggregate, including intervals,
raw samples and every failed criterion.

Amortize setup over a fixed horizon of 20 replays. In each pair, start both
arms from empty private state and charge all setup and construction work
needed to enable the workload, then run its declared replay sequence 20
times. Apply the same interval and 1.05 elapsed-time upper bound to the
paired totals. Charge cache creation and any candidate preprocessing to the
arm that uses it. Treat timing, resource failures and setup costs as results
even when all proof judgments match.
