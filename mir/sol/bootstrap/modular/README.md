# Sharing generated AnTT definitions during development

**Keep the stock path.** On kbld.uk, sharing preparation saved 28.1% of
the CPU used by the isolated experiment. Checking the same sequence with
stock definitions was cheaper still. The shared path used **8.2% more
CPU than stock**. The [adoption criteria](PROTOCOL.md) required a 10% net
saving and replication outside this codec.

## What was measured

[The driver](trace.py) starts one process per edit and uses independent
private build trees for two stock controls, shared and isolated. Each of
four rounds rotates these arms over CPUs 2–5. The five events are
cumulative. The proof edit adds parentheses to the instruction count proof.
The offsets edit adds zero to the initial checksum state. The common edit
adds zero to the base case of byte-list length. These are source changes
with unchanged answers. We measured invalidation, not a feature change.

Both experimental arms use the [earlier generated definitions](../derive/README.md).
The [shared path](step.py) reuses the stock elaborator's local prerequisites
during open normalization and imports the codec substitution proof into the
same 94-module graph. Isolated uses fresh probes on misses and separate
93-module table and 44-module codec graphs. Both arms build the parser and
offsets together in the table. Stock checks 91 modules. Every step runs
both unmodified kernels, prints the requested declarations with `--show`,
checks axiom reports and compares public signatures. The native Nat extension
is enabled. This includes printing and processing evidence. The earlier
RIV-216 bare replay measurements excluded that work.

| Event | Generated sources reused | Isolated vs stock CPU | Shared vs stock CPU | Shared vs isolated CPU |
| --- | --- | ---: | ---: | ---: |
| Cold | Neither | +79.26% | +9.93% | −38.78% |
| Restart | Both | +10.34% | +2.36% | −8.19% |
| Proof edit | Both | +12.28% | +2.01% | −9.41% |
| Offsets dependency | Take | +47.59% | +9.56% | −25.41% |
| Common dependency | Neither | +71.76% | +12.85% | −34.30% |
| **Complete trace** | | **+50.08%** | **+8.20%** | **−28.11%** |

These are medians of four within-round changes. The stock denominator is
the mean of two observations. Their median CPU gap was 0.60% for the whole
trace. Shared elapsed time rose 7.97% under this concurrent schedule and
the highest step RSS rose 4.55%. The [replay model](COSTS.md) estimates
the shared path first becomes cheaper after 7–13 checks without edits.
At 100 checks it saves 2.80% CPU, or 2.52% with one additional cold setup.
The model uses the initial full check and subsequent kernel costs only.
It does not describe the measured development loop above.

* [Source store](ARTIFACTS.md) binds observable parents, static facts and
  the tool and proof environment to reviewed source digests. Source hits
  never authorize a proof. [Recovery](recovery/README.md) tests interrupted
  publication, dependency drift, corrupt entries and failed proof verdicts.
* [Recursive group planning](PLANNER.md) charges a bounded set of variants,
  keeps opaque calls intact and can fall back to general or stock code.
  This pilot supplies the approved call graph explicitly. The two real
  checked modules use 4,884 of 5,000 source bytes. The [experimental
  policy](POLICY.md) requires the whole requested combination and falls
  back to stock when eligibility fails.
* [Fresh Rattle client](fresh/README.md) exercises a 492-byte unit compiled
  against another crate's interface. The frozen policy increased replay
  CPU by 1.37% on new and 1.15% on proved. A
  [guarded repeat](fresh/review.json) during review gave +1.88% and +1.85%
  respectively. Three other candidate units
  were refused by the original restricted codec before timing. See the
  [exact refusal sites and stock proofs](coverage/README.md).
* [Producer7](replication/README.md) checks an independent graph. Sharing a
  repeated addition in the original ten-claim induction audit did not
  produce a gain distinguishable from stock variation. The profiler could
  not attribute time to that expression. The initial comparison included
  a deliberately changed private body, so the corrected comparison omits
  only that body and checks an independent equality law.

[Raw development trace](results/trace.jsonl) · [Paired report](results/summary.json)
· [RIV-217](https://linear.app/river000/issue/RIV-217)
· [RIV-193](https://linear.app/river000/issue/RIV-193)

## Reproduction

Use the [pinned Rattle checkout](../../../WORKFLOW.md), Python 3.10+ and
GNU time on Linux. From the Mixie root, check the archived data and
exercise recovery with the reviewed binaries.

```sh
make -C mir check-modular-results
make -C mir test-modular-antt
```

For a new run, assign four available CPUs and a fresh output directory.
Allow about 5 GiB of scratch space for the full declaration reports.
The fresh-client and Producer7 directories have separate reproduction
commands. The guarded fresh experiment stops on unreviewed inputs.

```sh
taskset -c 2,3,4,5 make -C mir trace-modular-antt MODULAR_WORK="$PWD/out/modular-run"
```

## A separate opportunity in stock verification

[Checking two clients in one stock process per kernel](joint/README.md)
saved 30–35% replay CPU on this pair. Their 36 common modules are checked
once per invocation. Both clients are already elaborated in this comparison.
[Definition read counts](lookup/README.md) explain why we stopped targeting
the Producer7 sum.

A [cold end-to-end check](joint/README.md#from-rattle-source-through-both-kernels)
saved **27.37% CPU** on the same pair including Rattle compilation and AnTT
elaboration. Run `make -C mir verify-modular-pair` with the pinned tools to
check all 14 claims together. Both stock kernels remain mandatory.

## Ten-project verification

The [larger stock run](scale/README.md) verified 177 unique modules and
24 named claims, saving 60.86% CPU compared with ten separate cold
checks. Run `make -C mir verify-antt-scale` for the pinned suite. Adding
specialization cost 4.28% over the five-event sequence and did not pass
the independent test.

## Persistent checks across edits

Run `make -C mir verify-antt-incremental` to reuse verified AnTT objects
while checking all 24 named statements with both stock kernels each time.
On the five-event sequence the [incremental path](incremental/README.md)
saved 10.61% CPU. A separate three-arm run attributed most of the improvement
to faster report processing. Specialization still cost 3.67% more CPU than
the matched persistent controls.

## Generating Take and Offsets without probes

The [direct generation experiment](probes/README.md) removes seven auxiliary
AnTT calls on a cold build. It saved 2.31% CPU over incremental stock in
the confirmation run, below the RIV-217 threshold. Try the reviewed graph
with `make -C mir verify-antt-direct`. The ordinary verifier stays the default.

## Self-application in AnTT

[SelfMix](selfmix/README.md) specializes its own syntax to produce a
compiler generator. Its two generated compilers supply the arithmetic in
Take and Offsets. Both kernels replay the generated programs and the
180-module joint proof. Run `make -C mir demo-antt-selfmix` for a standalone
example or `make -C mir verify-antt-selfmix` to bootstrap from source.
