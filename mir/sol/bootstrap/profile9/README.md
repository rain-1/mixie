# Normalization and conversion on tuning proofs

RIV-145 replays the [live proved-kernel profile](../live/README.md) on the
expanded optimizer's self-application and the Strides production proof
plus typed verdict. It also checks the [producer7 induction audit](../producer7/README.md)
with the source checker and separately replays its artifact through the
proved kernel. The two large inputs are pinned by the [D1 tuning
manifest](../corpus/README.md). Producer7 is an additional tuning workload
generated from its committed proof sources. The holdout remains unopened.

The reprofile gives a no-go for a mode-only production change. Conversion
takes 11.03% of diagnostic wall time on Strides and 5.09% on
self-application, where reduction dominates.
The experiments establish diagnostic work shares and agreement with stock
judgments. Production savings would require a separately timed change.

## Wall time, observer cost, and counts

Each live trial runs stock twice and the diagnostic binary once with one
proved-kernel worker. The two stock executions give the A/A gap.
Observer cost is diagnostic wall time less the mean stock wall time in
the same trial. This estimate includes probe execution, altered code
generation and host variation. All item counts and full judgment
fingerprints matched stock within each experiment, and the large
workload fingerprints also matched the initial live profile. Stock and
both diagnostic builds passed 66 compact direct-checker tuning judgments
each, covering acceptance and type, parse and resource refusals across
both kernels. [Stock](controls-stock.log) · [Live probe](controls-profiled.log) ·
[Phase probe](controls-phases.log)

The independently generated producer7 caches had matching directory
digests over their checked artifacts. Their printed paths account for the
difference between replay fingerprints across experiments. [Live samples](live.jsonl) ·
[Producer7 samples](producer7.jsonl) · [Path check](producer-path-check.json)

| Workload | Items | Stock median | Diagnostic median | Stock A/A gaps | Median paired observer cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Self-application | 15,320 | 4.926 s | 8.331 s | 1,417 and 1,096 ms | +3,324 ms (+67.5%) |
| Strides | 58,235 | 5.544 s | 8.671 s | 336 and 40 ms | +3,201 ms (+57.7%) |
| Producer7 | 5,564 | 0.469 s | 0.656 s | 60 and 5 ms | +190 ms (+40.5%) |

The normalization probe counts `eval::normal` in both modes. Conversion
counts entries to `conv::eq` and `conv::eq_opened`, including recursion.
Their exclusive timings subtract nested timed children. A conversion
parent may call normalization, and a normalization parent may call
reduction. Exclusive attribution avoids counting the nested timed body
twice. Surrounding probe work and untimed callees still accrue to their
enclosing span. The reported counts include fast paths, and conversion
entries are distinct dynamic calls that may belong to one comparison.

| Workload | Normalization calls and share | Conversion calls and share | Reduction calls and share |
| --- | ---: | ---: | ---: |
| Self-application | 15,941,285 · 8.09% | 1,730,772 · 5.09% | 5,379,746 · 37.56% |
| Strides | 13,057,812 · 5.18% | 4,629,014 · 11.03% | 3,396,286 · 15.90% |
| Producer7 | 298,081 · 3.44% | 163,591 · 8.77% | 86,957 · 6.90% |

Share is the median of exclusive diagnostic time divided by wall time.
Eager mode accounts for 89.2%, 52.1% and 41.0% of the respective
reduction counts. The eager choice is already fixed in callers of
`opened` and `whnf`. The recursive `knot` edge into `force` forwards
the mode as data. The counts give the dynamic mix, while a copied body
only removes mode tests where the caller or specialized edge supplies a
known mode.

## Loading, elaboration and kernel phases

Producer7's fresh `antt check` took 6.967 s in one run and 4.410 s in
the other. Each admitted 86 declarations and elaborated 47 dependencies.
This is source-checker wall time, including parse, elaboration, its
kernel admissions and writing the cache. The standalone
`antt-core` runs start from the resulting binary artifacts and perform
no surface elaboration. Subtracting replay time from source-checker time
would mix checking paths and cannot isolate elaboration. The timed
producer7 scope is the induction audit. Its symbolic execution,
correspondence and solver mutation tests are separate steps.

The phase build keeps the live probes and adds the spans below. All times
are exclusive, including `kernel.replay`, which excludes work attributed
to its instrumented children. The fresh source check is timed separately.
[Phase samples](phases.jsonl) · [Producer7 phase samples](producer7-phases.jsonl)

| Probe | Work covered |
| --- | --- |
| `input.read` | Read supplied files and directory entries and process artifact headers. |
| `input.register` | Decode checked files, build indices and resolve names and references for replay. |
| `kernel.replay` | The replay's `All::check` call, including driver work outside measured children. |
| `kernel.part` | Proved-kernel per-part work outside measured children, including validation and commit. |
| `kernel.prepare` | Construct kernel terms and the admission row from the decoded part. |
| `kernel.judge` | Kernel judgment work outside normalization, conversion and other measured children. |
| `arena.build` | Store node construction and backing arena allocation reached at `store::build`. |

| Exclusive time in ms | Self-application | Strides | Producer7 |
| --- | ---: | ---: | ---: |
| Input read | 22.6 | 207.9 | 6.9 |
| Input registration | 44.4 | 188.6 | 8.3 |
| Replay outside measured children | 248.4 | 574.8 | 34.3 |
| Kernel part outside measured children | 310.5 | 599.0 | 40.1 |
| Kernel preparation | 312.1 | 707.0 | 42.1 |
| Kernel judgment outside measured children | 1,095.1 | 2,419.3 | 136.1 |
| Kernel arena node construction | 767.6 | 506.7 | 30.8 |

The phase build observed 9,589,052, 12,956,059 and 513,562 arena
node builds, respectively. Its paired observer cost was +7.699 s on
self-application and +2.477 s on Strides, each from one triplet. Their
A/A gaps were 1.799 s and 2.901 s. Producer7 added two triplets with
22 and 66 ms A/A gaps and a +182 ms median observer cost. The phase
build reproduces the live call counts. Shared-host variation and the
extra hot arena probe affect phase timing.

The arena probe measures node construction, including packing and creating
nodes in an arena. It does not cover every allocator call, arena growth,
pool buffer take/return, or memory use in the front end. Startup,
built-in setup outside the instrumented spans, some frame decoding,
driver book-keeping and final output also contribute to the remaining wall
time. These are aggregate exclusive spans and cannot identify the
allocation cost of one particular parent operation.

## Payoff compared with the controls

The largest observed A/A gap divided by a call count gives a
break-even scale for uniform savings at every counted call. These gaps
describe the samples on this host. They do not predict the next trial.
Savings on only a fraction of those calls need to be proportionally
larger.

| Workload | Normalization break-even | Conversion break-even | Eager reduction break-even | 10 ns saved per eager reduction |
| --- | ---: | ---: | ---: | ---: |
| Self-application | 89 ns/call | 819 ns/call | 296 ns/call | 48.0 ms |
| Strides | 26 ns/call | 73 ns/call | 190 ns/call | 17.7 ms |
| Producer7 | 202 ns/call | 369 ns/call | 1,694 ns/call | 0.36 ms |

Eliminating the entire measured exclusive normalization and conversion
spans would remove about 1.10 s on self-application, 1.41 s on Strides,
and 80 ms on producer7 within the diagnostic timing model. The observed
observer cost precludes using these as bounds on production savings. At
10 ns per call, even a change applied to every conversion entry would
save about 17 ms, 46 ms, and 1.6 ms respectively. Strides would need a
change with much larger savings per eligible call, or a more precise
timing setup to resolve a small effect.

The [WAITING patch](../speed/WAITING.md) removes some scratch-buffer
traffic in both evaluator modes. In the new release control, paired
savings were −169 and +1,843 ms on self-application, and +3,677 and
+625 ms on Strides. Their largest stock A/A gaps were 4,684 and
4,114 ms. The self-application sign changed between trials and the
Strides sign changed from the earlier experiment. The wait-buffer
optimization still has insufficient timing evidence for promotion.
Its stock and patch binaries differ by 320 bytes of text.
[WAITING samples](waiting.jsonl)

The [mode specialization control](../linker/README.md) rechecked
self-application with stock, S1-linked and direct optimized development
binaries. Medians were 8.899 s, 10.594 s and 7.794 s. The S1-linked
build was slower than stock in two of three rotated trials, and the
direct build was faster than stock in two of three. Stock alone ranged
from 6.826 to 11.732 s. There is no paired A/A in this control. Each
binary reproduced all stock judgments and the direct and S1-linked
results do not establish a reliable speedup. [Mode samples](mode.jsonl)

## Reproduce

From the repository root, use the [pinned Rattle
checkout](../../../WORKFLOW.md), the existing output artifacts and
locally available CPU IDs. The recorded live and WAITING replays used
CPU 7, the producer7 audit used CPU 6, and the phase build used CPUs 0–5.
Several control runs overlapped work on other CPUs on the shared host.
Use a fresh scratch directory for the phase build and each source audit.
The old release and optimized development binaries have different
fingerprints. Compare wall time within an experiment.

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir -p out/expanded/temp out/profile9
export TMPDIR="$PWD/out/expanded/temp"
export ANTT_CACHE_DIR="$PWD/out/front-native-cache"
d=mir/sol/bootstrap/profile9

taskset -c 7 python3 -B mir/sol/bootstrap/live/check.py \
  --work-dir out/live2 --pairs 2 > out/profile9/live.jsonl
taskset -c 6 python3 -B "$d/replay.py" --experiment producer7 \
  --profiled out/live2/profiled > out/profile9/producer7.jsonl
taskset -c 7 python3 -B mir/sol/bootstrap/speed/check-waiting.py \
  --work-dir out/speed3 --pairs 2 > out/profile9/waiting.jsonl
taskset -c 6 python3 -B mir/sol/bootstrap/linker/compare.py > out/profile9/mode.jsonl

taskset -c 0-5 python3 -B "$d/build.py"
taskset -c 7 python3 -B "$d/replay.py" --experiment phases \
  --profiled out/profile9/phases/phases --pairs 1 > out/profile9/phases.jsonl
taskset -c 5 python3 -B "$d/replay.py" --experiment producer7 \
  --producer-dir out/profile9/producer7-phases --profiled out/profile9/phases/phases \
  > out/profile9/producer7-phases.jsonl

for bin in out/live2/stock out/live2/profiled out/profile9/phases/phases; do
  taskset -c 4 python3 -B mir/sol/bootstrap/corpus/replay.py \
    --checker "$PWD/$bin" --workload direct-checker \
    > "out/profile9/controls-${bin##*/}.log"
done
python3 -B "$d/summarize.py" out/profile9/*.jsonl
```

See the [live build](../live/README.md), [WAITING build](../speed/WAITING.md)
and [mode linker](../linker/README.md) to recreate the control binaries.
Use their explicitly named tuning arguments for any supplemental replay.
The producer audit overrides `ANTT_CACHE_DIR` with its own fresh cache.
Both timed diagnostic binaries are experiments in disposable AnTT
copies. The upstream proof is for the stock implementation.
