# Incremental joint verification for ten AnTT projects

**Keep the stock definitions and opt into reuse for repeated checks.**
The improvement applies to ordinary AnTT. The two specialized definitions
still cost more CPU in the full development sequence.

## Check the working tree

Use Linux, Python 3.11+, the [pinned Rattle checkout](../../../../WORKFLOW.md)
beside Mixie and the reviewed stock AnTT binaries. From the Mixie root run

```sh
make -C mir verify-antt-incremental
```

Repeat that command after editing proofs. The default private store is
`out/antt-incremental`. Override it with `INCREMENTAL_STORE=/absolute/path`.
To check a different snapshot of the same ten projects, set
`INCREMENTAL_SOURCES=/path/to/bootstrap`. For retained compiler logs and
the full audit, use a new work directory and the same tools on PATH.

```sh
d=mir/sol/bootstrap/modular/incremental
python3 -B "$d/live.py" --store "$PWD/out/antt-incremental" --work "$PWD/out/replay-01"
```

The JSON result gives the reference graph, affected projects, roots actually
elaborated, restored object count, signature and object digests, and both
kernel names. Every successful check has run both unmodified kernels over
the entire graph, even if the root list is empty. The stock graph has 177
modules, 11,563 items and 24 named statements. Native Nat remains enabled.

## What survives an edit

* [The environment key](TOOLCHAIN.md) binds both binaries, project configs,
  the resolved library trees, audit flags and reviewed scale manifest.
  A mismatch stops the command. Use a private, trusted store directory.
* The command takes a private source snapshot and checks the live sources
  again before publication. Keep the project layout, mounts and public
  proof signatures fixed. New modules, deleted files, symlinks inside the
  source trees and incompatible configs require review.
* Four reviewed stock snapshots have independently pinned object digests.
  Exact hits are copied and hashed into a fresh private cache. A missing
  or damaged object triggers [root selection](SCHEDULE.md). On a new edit,
  the checker [invalidates the entire changed project and every mount
  consumer](IMPACT.md), relative to the stock cold snapshot. It rebuilds
  these roots on **every** invocation until their objects are independently
  pinned. Only unchanged, reviewed objects enter [persistent storage](CAS.md).
* Both kernels check every item. The checker requires both summaries,
  zero skipped files, all named signatures, and an axiom-free dependency
  report for each named statement. It checks object identities before and
  after the audit. No verdict is cached. Compiler, kernel or report failures
  abort without publishing or retrying under weaker checks.

The [ABI test](edit_case/README.md) restored 176 objects and rebuilt only
ABI. An invalid replacement proof failed type checking. Adding a theorem
to MirSem restored 109 objects, rebuilt MirSem, Heap, CoreCalls and SegCert,
and matched the [clean result](edit_case/transitive.json) on all object
identities and 11,566 items. See also [damage recovery](damage/README.md),
[rollback and staged isolation](rollback/README.md), [concurrent
publication](RACE.md) and [audit refusal](REFUSAL.md).

## Where the 3.87 seconds went

The [archived four rounds](ORIGINAL.md) gave a median 3.872 additional
non-audit CPU seconds for specialization, against a 0.073 s control gap.
The original trace measured this as a residual. The [instrumented
rerun](REVIEW.md) measured **3.805 s** of extra non-audit CPU. Preparation
added 6.487 s and elaboration saved 2.595 s. Report processing added just
0.128 s relative to stock. The audit itself saved 1.360 s. Phase medians
are computed independently and need not sum to the median total.

A [separate preparation profile](setup_profile/README.md) found 4.391 s
in generation probes and 1.266 s in fingerprinting, out of 5.729 CPU seconds.
Identity calculation and source lookups together took 1.741 **milliseconds**.
Reusing the verified environment removed repeated fingerprint work.
Generation on cold and changed inputs still outweighs the specialization
benefit. The [cache record experiment](records/README.md) found that copying
another 12.1 MB of auxiliary data saved only 91–138 ms of frontend CPU per
edited event. This implementation persists checked objects alone.

## Results on kbld.uk

The [primary protocol](PROTOCOL.md) used three rounds with two stock
controls and two persistent controls. Each process checked one of five
successive states. The [90 observations](results/trace.jsonl) cover the
same source, object and proof obligations as the [scale run](../scale/README.md).
The timed driver prepares the reviewed edits. The live command checks
current files and uses conservative invalidation on unfamiliar edits.

| Event | Stock objects restored | CPU saved by incremental stock vs original |
| --- | ---: | ---: |
| Cold | 0/177 | 1.63% |
| Restart | 177/177 | 17.77% |
| Proof edit | 176/177 | 12.13% |
| Checksum edit | 175/177 | 16.52% |
| Shared dependency edit | 175/177 | 16.63% |
| Full sequence | | **10.61%** |

The primary comparison saved CPU in all three rounds. Peak RSS increased
1.38% and elapsed time increased 19.94%. Other jobs overlapped the primary
run, including a frontend experiment sharing CPU 3. The two incremental
controls differed by 14.664 wall seconds at the median. See the [complete
summary](results/summary.json) and [independent review](REVIEW.md).

A [follow-up](ABLATION.md) used separate worker CPUs and rotated all three
arms through them. Each comparison won all three rounds on CPU and wall
time. These are medians of within-round ratios for the same five events.

| Change and baseline | CPU saved | Elapsed saved |
| --- | ---: | ---: |
| Single-pass reader vs original | 7.96% | 7.99% |
| Add object reuse vs reader alone | 2.70% | 2.05% |
| Combined vs original | **10.62%** | **9.87%** |

The [45 observations](results/ablation.jsonl) and [totals](results/ablation.json)
show that most of the gain comes from reading the report once. Object reuse
also pays for itself after identity checks, copies and publication. Cold
means empty application caches. All measurements used one machine and one
family of edits. Scheduling and OS cache effects remain possible.

**RIV-217 stays open.** Specialization cost 4.57% more CPU in the rerun
against ordinary stock and 3.67% more with matched persistent controls.
The combined staged path saved 6.97% against the original stock controls.
There is no qualifying 10% specialization win or independent replication.
The default verifier and the holdout remain unchanged.

## Reproduce

From the repository root, the first command validates the saved traces and
runs the offline tests. The second runs real clean, warm, edited, damaged,
rollback and refusal cases in private scratch. The third needs GNU time,
CPUs 0–5 and about 5 GiB of scratch under TMPDIR. Set TMPDIR to a large
private directory for live tests and benchmarks.

```sh
make -C mir check-incremental-results
make -C mir test-antt-incremental
make -C mir bench-antt-incremental
```

For the follow-up with the same environment, use an unused results path.

```sh
d=mir/sol/bootstrap/modular/incremental
python3 -B "$d/ablate.py" "$PWD/out/reader-study"
python3 -B "$d/check_results.py" --ablation "$PWD/out/reader-study/trace.jsonl"
python3 -B "$d/independent.py"
```

After the primary run we tightened the reader to bind each axiom row to
its preceding signature and require an exact final verdict line. We replayed
the parser over all 90 original reports and matched all signature hashes
and item counts. The follow-up used the stricter reader. The first attempt
at the follow-up stopped because the CLI did not expose the reader-only
arm. The saved trace is the complete run after that fix.
