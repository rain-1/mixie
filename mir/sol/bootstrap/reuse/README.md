# Reusing specialized AnTT definitions across modules

Two ordinary AnTT modules can be built separately, proved once, and imported
unchanged into different proof graphs. Both stock kernels still check every
import on every timed run. The useful choice depends on the client and kernel.

## Results on kbld.uk

Median paired changes in CPU time for a complete kernel replay. Negative
values mean less CPU consumed. The last column gives the typical gap between
two runs of the unchanged proof in the same round.

| Proof workload | Kernel | FastTake | FastOffsets | Both | Stock gap |
| --- | --- | ---: | ---: | ---: | ---: |
| Instruction table | new | −6.1% | −5.6% | **−10.0%** | 1.0% |
| Linked Theorem 8 | new | −5.6% | −4.5% | **−9.5%** | 2.1% |
| Five crate round trips | new | −5.5% | −4.4% | **−9.0%** | 1.6% |
| Instruction table | proved | +2.4% | **−3.6%** | −1.5% | 1.6% |
| Linked Theorem 8 | proved | +1.8% | **−2.3%** | −1.3% | 0.9% |
| Five crate round trips | proved | −3.0% | −2.8% | **−5.0%** | 1.9% |

Both modules together won all ten rounds on each `new` workload. The
`proved` kernel gives us a reason to keep the modules independently
selectable. On the table and linked theorem, FastTake alone lost every
round. Adding it to FastOffsets also increased peak memory above stock.
On the crate workload the combination won every round in both kernels.

| Workload | Kernel | Median CPU seconds, stock → both | Peak RSS change, both | Wall change, both | Stock wall gap |
| --- | --- | ---: | ---: | ---: | ---: |
| Instruction table | new | 1.351 → 1.228 | −10.4% | +1.6% | 11.1% |
| Linked Theorem 8 | new | 1.634 → 1.492 | −9.7% | −9.3% | 15.9% |
| Five crate round trips | new | 1.430 → 1.294 | −6.6% | −8.0% | 11.9% |
| Instruction table | proved | 1.954 → 1.920 | +3.5% | −5.9% | 8.8% |
| Linked Theorem 8 | proved | 2.534 → 2.519 | +4.7% | +1.9% | 12.1% |
| Five crate round trips | proved | 2.830 → 2.697 | −1.1% | −14.5% | 13.3% |

Wall time varied substantially on the shared machine. Use the CPU figures
for estimating work saved. A consistent reduction in elapsed build time
remains unestablished. Construction and the first isolated two-kernel audit
cost 5.326 CPU seconds for FastTake and 5.715 for FastOffsets (15.96 seconds
elapsed in total). Dividing this combined CPU cost by the median per-round
CPU savings gives about **83 table, 71 theorem or 87 crate replays** on
`new` to cover module construction alone. This estimate excludes compilation
of clients, validation runs, invalidations and testing alternative policies.
FastOffsets alone costs about 83 table or 96 theorem replays on `proved`.
For a one-off check keep the ordinary definitions.

### What was measured

* The [table](../instrtable/README.md) decodes and certifies the 54,072-byte
  pinned producer, including 3,701 instructions. The [linked theorem](../theorem8/)
  imports the same expensive `decode-pinned` proof. These workloads are
  nested. Their graphs grow from 91 to 93 and 97 to 99 modules, respectively.
* An independent client compiles analysis, emitter, optimizer, template and
  projection from Rattle source using their real crate interfaces. It proves
  `bind (decode-unit bytes) encode-unit ≡ ok bytes` for each of the five
  resulting MIR files, 52,265 bytes in total. It uses `Pinned.unchunk` to
  reconstruct literals and excludes `InstrTable.Bind` entirely. Its graph
  grows from 43 to 45 modules. This checks serialization. Execution
  semantics of the five programs are outside the claim. All three workloads exercise the same codec.
* Every build reused the requested objects (24,865 and 22,971 bytes).
  A warm rebuild using a second output tree reproduced all twelve sets of
  proof objects byte for byte. The manifests include compilation times from
  one build, which are outside the replay timings.

[Raw table and theorem trials](results/linked/) and
[raw crate trials](results/crates/) include each input manifest, observations
and summary. The server had an Intel Core i5-9400F. The runs used
`REUSE_TIMING_FLAGS=--parallel` with separate CPU affinities (3,4 for
the first suite and 1,2 for the second). The default runs the kernels
sequentially. Each measured process was single-threaded, ran the stock
kernel on all objects and had to pass. The table and theorem alternate.
Each of ten rounds rotates and reverses the order of the four configurations
plus a second stock control. There are 300 complete checks in total.

For stock observations A and A′ set S = (A + A′)/2. Each percentage is
the median of B/S − 1 over the ten rounds. The stock gap is the median of
|A − A′|/S. Absolute medians need not have the same ratio. CPU includes
child user and system time and the GNU time wrapper. RSS is the checker's
peak resident set from GNU time. Digests of verdict output are checked for
stability within each build and kernel. The stock gap describes variability. It provides
no confidence interval.

### Why these definitions

[Diagnostic profiling](results/profile.json) pointed to repeated list
traversal in `decode-pinned`. Counts attributed to `drop-front` fell from
2.47 million to 0.76 million after specialization. The probe counts
interpreter steps in hot entries only. Ownership of shared subterms is
approximate and entries with at most 100 steps per reset are omitted.
Single diagnostic timings have no role in the performance table.

[Six additional tuning trials](results/screen.json) cover widths four and
sixteen, list append, length, prefix and suffix operations, and independent
fixed-width readers and writers. Two pairs per kernel on the table are
exploratory. The table served for tuning, and the reserved holdout stayed
untouched.

## What gets specialized

* [FastTake](results/FastTake.antt) batches eight steps of
  [`Bytes.take`](../instrtable/src/Bytes.antt). Stock `antt nf` computes the
  [open normal form](results/normal.txt) for a symbolic eight-element prefix,
  cursor and tail. The generator inserts that order and cursor update into a
  recursive wrapper. One successful return wraps eight bytes. The original
  parser handles a short input or a count below eight. The `region` wrapper
  keeps its parser argument dynamic.
* [FastOffsets](results/FastOffsets.antt) specializes the four `word-at`
  offsets in [the wire format](../instrtable/src/Checksum.antt). AnTT
  normalizes each read on a symbolic 32-byte block. The residual loop matches
  a complete block once, updates four lanes with the original `mix`, and
  calls itself on the tail. The original definition still handles the final
  block, including its padding rules. This module has no dependency on FastTake.

This is bounded source specialization. Python supplies the block patterns,
recursion, proof templates and [explicit call sites](sites.py). AnTT supplies
the open computations and checks the result. There is no new AnTT interpreter,
general Rust optimizer, or new reduction rule. The
[Mixie dispatch experiment](../stageantt/README.md) is separate. Neither
experiment is on the production verification path.

## What the proof covers

1. `batch-law` and `region-law` quantify over the length, absolute position,
   input and, for regions, result type and continuation. Induction uses a
   local proof that pushing eight bytes at once preserves errors and successful
   results. `walk-law` covers arbitrary block counts, lanes and lists.
   `full-blocks-law` gives the original wire checksum for every list.
2. [Codec](Codec.antt.in) abstracts the three operations in the actual
   [Wire](../instrtable/src/Wire.antt) decoder and
   [Unit](../instrtable/src/Unit.antt) bodies. The [driver](codec.py) checks
   that substituting the names gives the measured bodies. The kernels check
   paths between the two instantiations for **every input list and every
   unit**. This proves equality for the open definitions. The textual
   extraction and correspondence with the separately compiled modules remain
   host checks. A [further client](Controls.antt) proves substitution under an
   arbitrary typed consumer and checks thirteen edge cases.
3. [Prepare](prepare.py) copies the reviewed package into fresh scratch
   projects. It checks five original binding statements and three additional
   statements in the linked client. [Crates](crates.py) checks five more
   statements on freshly compiled Rattle units. Each client with the same
   inputs must have identical printed public signatures across configurations.
   Signature equality alone would miss changes inside a definition.
4. [Kernel audit excerpts](results/audits.txt) report no axioms. The native
   natural-number extension remains enabled. [Negative controls](results/controls.txt)
   cover a wrong cursor, wrong lane, changed producer image, stale parents,
   changed stride or extensions, and damaged source and object files.

The [private store](store.py) identifies entries by kind, width, generator
sources, tool binaries, library snapshot, native extensions and immediate
source dependencies. A change to Checksum invalidates the offset entry while
the parser remains reusable. The driver also pins the reviewed call sites and
stops on drift. Each client starts with only the requested specialized objects
in its cache. A rebuild, byte change, extra module or failed kernel audit stops
the run. Receipts detect accidental changes. Use a private, trusted directory
since someone who can replace both an object and its receipt can rewrite both
hashes. The frontend can reuse elaboration, while stock `antt-core` replays
the whole graph.

## Reproduce

From the Mixie root, use Linux, Python 3.10+, GNU `time`, Make and the
[sibling Rattle checkout](../../../WORKFLOW.md) at
`3237c1496bb7566637d2bacf51c67d8c984d4e56`. Build the stock tools with
`make -C mir tools` if needed. The crate test also needs the Rattle compiler
that writes `178810e5606b0129` MIR. Set `RATTLE_BIN` or use `.tools/rattle`.
Use a fresh work directory on each run. Keep the store between runs.

```sh
export REUSE_WORK="$PWD/out/antt-reuse-cold"
export REUSE_STORE="$PWD/out/antt-reuse-store"
make -C mir source-reuse-antt
make -C mir crates-reuse-antt
make -C mir bench-reuse-antt
make -C mir bench-crates-reuse-antt
make -C mir check-reuse-results
```

The last target checks the archived manifests, inputs, residual sources and
timing arithmetic without building the compiler. To compare a warm rebuild,
run the following in the same shell.

```sh
cold="$REUSE_WORK"
export REUSE_WORK="$PWD/out/antt-reuse-warm"
make -C mir source-reuse-antt crates-reuse-antt
for group in clients crates; do
    python3 -B mir/sol/bootstrap/reuse/results.py --compare "$cold/$group" "$REUSE_WORK/$group"
done
```

To repeat the exploratory tuning or diagnostic builds use
`make -C mir screen-reuse-antt` and `make -C mir profile-reuse-antt` after
preparing the clients. The latter builds disposable Rust binaries offline
and needs the pinned Cargo dependencies. Diagnostic binaries stay outside
the timed runs and must agree with the stock verdict.
