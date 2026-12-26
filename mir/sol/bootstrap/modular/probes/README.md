# Generating Take and Offsets without normalization probes

**Direct generation saved 2.31% CPU and 2.55% elapsed time over incremental
stock.** It won all four confirmation rounds, at a cost of 2.04% more
peak RSS. Keep it experimental. RIV-217 requires at least 10% net CPU
savings and a repeatable gain on an independent family.

## Try it

Use the [pinned Rattle checkout](../../../../WORKFLOW.md), the reviewed
AnTT executables on PATH and Python 3.11+ on Linux. From the Mixie root run

```sh
make -C mir verify-antt-direct
make -C mir verify-antt-direct PROBE_EVENT=restart
```

This checks the frozen ten-project workload, including generated modules
and the codec substitution proof. It prints a new audit directory on each
invocation. The default persistent store is under `out/antt-probes/state`.
Set `PROBE_WORK` to an unused absolute directory to start cold. The other
reviewed event names are `proof`, `offsets` and `common`. These apply
cumulative edits to a private copy. For everyday edits to the original
source trees use [incremental stock](../incremental/README.md).

## What changed

The [Take generator](../../derive/parser_batch.py) derives the open cursor
expression by applying the recognized advance once per input byte. The
[Offsets generator](../../derive/offsets.py) reduces bounded reads of a
known list prefix using the slice, spacing, radix and little-endian equations.
Both paths use the existing law emitters. This is a bounded optimization
for these definitions. It does not evaluate arbitrary AnTT.

On a source miss the direct arm derives the module from the inputs.
It checks its digest against the reviewed source before publishing bytes.
[The original engine and the direct engine use different source keys](SOURCE.md).
Only independently pinned objects can move between them. The
[invocation audit](calls/README.md) counted two extra checks and five
normalizations on the previous cold path. The direct cold path kept the ten
root checks and the joint replay. A restart restored 180 objects and still
ran both kernels.

* [Fifteen differential comparisons](differential/README.md) matched
  real normalization byte for byte, including other widths and changed
  cursor and word equations.
* [Input controls](SHAPES.md) guard against unrecognized equations,
  overlapping clauses, repeated binders and out-of-range reads. The
  integrated path accepts only the reviewed input and output graphs.
* [Incorrect cursor and lane implementations](laws/README.md) failed at
  the unchanged batch and walk laws. The good modules passed both kernels.
  The [rollback exercise](rollback/README.md) checked restart, proof edit,
  rollback and switching engines in the same store.
* The [retained graph check](graph/README.md) reproduced the same object,
  source, statement and law identities in all 80 staged cases across
  both experiments. Each staged check covered 180 modules, 11,635 items,
  24 public signatures and six additional laws. The stock graph has 177
  modules and 11,563 items. Both stock kernels replay the full graph with
  native Nat enabled. The named statements require zero axiom dependencies.

## RIV-217 comparison on kbld.uk

We [fixed the comparison](PROTOCOL.md) before timing. Each round measures
cold, restart, proof edit, checksum edit and shared dependency edit in
separate processes. The controls are two runs of ordinary incremental
stock. The original staged arm is called `fast` in the traces. Each table
entry compares complete sequences within rounds and takes the median.
Negative changes mean lower costs.

| Comparison in the confirmation run | CPU | Elapsed | Peak RSS |
| --- | ---: | ---: | ---: |
| Previous staged path vs incremental stock | +2.53% | +3.09% | +1.98% |
| Direct vs incremental stock | −2.31% | −2.55% | +2.04% |
| Direct vs previous staged path | −4.68% | −6.28% | −0.27% |

The [initial run](results/initial.jsonl) at 7339c12 saved 2.26% CPU vs stock.
After strengthening the input guards we ran the same comparison again at
d87eda2. In [the confirmation](results/confirmation.jsonl), median sequence
CPU was 51.371 s for stock and 50.185 s for direct. Direct saved 1.186 s
in paired medians. The two stock controls differed by 0.117 s at the median.
The four workers rotated across CPUs 1–4. Other jobs ran on the same host.
All results come from one machine and one reviewed edit sequence.

**Preparation fell from 5.158 s to 0.061 s.** The previous generator
[returned prerequisite objects](profile/README.md) to the verifier.
Removing the probes added 2.237 s of elaboration CPU. The paired net
saving over the previous staged path was 2.477 s including the audit and
all other phases. See the [phase accounting](shift/README.md) for per-event
effects. Medians of individual phases need not add to the median total.

The [independent review](REVIEW.md) confirmed the result. A separate
[Producer7 repeat](noncodec/README.md) measured a different sharing
optimization. Its 0.40% median gain was within the 1.88% median stock
gap. No independent replication has been established. The default and
sealed holdout remain unchanged.

## Next target

The confirmation still needs about 3.95 CPU seconds of savings per
sequence to reach the CPU threshold. Preparation now accounts for just
0.12% of direct CPU. The joint audit accounts for 58.74%. Profile the
cost of repeated reductions on real proof terms before choosing another
transformation. A count of references alone cannot establish that a
definition dominates kernel time.

## Reproduce the checks

```sh
make -C mir check-probe-results
make -C mir test-antt-probes
make -C mir bench-antt-probes
```

The first command validates both traces and recomputes [initial](results/initial.json)
and [confirmation](results/confirmation.json) statistics. The second runs
real generation, receipt, law and rollback controls. The benchmark requires
GNU time, CPUs 1–4 and about 5 GiB of scratch under PROBE_WORK. It writes
a new four-round run, summary and graph checks. For the independent
calculation on archived measurements, run
`python3 -B mir/sol/bootstrap/modular/probes/independent.py`.
