# Can generated AnTT definitions pay for their own proofs?

**Keep stock checking enabled.** The generated variants recovered at least
96% of the hand-directed CPU savings on each measured graph and kernel.
Their setup still costs about 13 CPU seconds. Even 100 unchanged replays
fell well short of the [10% net saving required for adoption](PROTOCOL.md).
The [independent memory experiment](independent/README.md) found no
convincing benefit.

## From checked definitions to checked replacements

The [earlier reference experiment](../reuse/README.md) supplied the
recursion and block layout by hand. This pilot uses bounded source
recognizers and the stock AnTT normalizer. Its output is ordinary AnTT.

* [Parser batching](PARSER.md) identifies a structural parser, evaluates
  an open eight-byte prefix, derives the cursor advance and retains the
  original region continuation. The law covers errors, short lists,
  arbitrary lengths and starting positions.
* [Shared reads](OFFSETS.md) extracts the stride, field updates and access
  plan and evaluates the reads on a symbolic prefix. Four reads share one
  list match in the resulting 32-byte loop. The generator also handled a
  renamed 24-byte layout with different offsets.
* [List folds](folds/README.md) derive both the implementation and proof
  from a single recursive expression. After freezing this generator, an
  independent author supplied [weighted-subset folds](challenge/README.md).
  Both stock kernels accepted two all-input laws and 28 equations against
  a subset-enumeration oracle. A fold with two recursive calls passed
  through unchanged. Both kernels rejected a changed coefficient under
  the original core proof.

Python still supplies three distinct transformation rules, the recognized
surface syntax and the proof schemes. The two codec rules expect particular
entry names and module interfaces. Call sites and the parser batch width
are explicit. The new family exercises the fold rule only. These results
leave automatic selection of optimizations, a general typed frontend and
generation by Rattle self-application open.

[Preparation](prepare_clients.py) checks the source identities, generates
[FastTake](results/FastTake.antt) and [FastOffsets](results/FastOffsets.antt)
and builds them separately. Both stock kernels check their laws, then replay
the public claims in each client with no axiom dependencies. The native
natural-number extension stays enabled. The [open codec proof](../reuse/codec.py)
checks substitution in the extracted decoder and encoder for arbitrary inputs.
Host checks relate those bodies to the measured files. [Controls](controls.py)
also exercise an arbitrary typed consumer, 13 boundary equations, damaged
objects, an incorrect cursor and an incorrect lane. A failed check stops
the experiment. The production checker and original clients stay unchanged.

## Measurements on kbld.uk

The [protocol](PROTOCOL.md) was fixed at 109dbe5. The instruction table
checks a 54,072-byte producer. The linked theorem imports that same proof.
The graphs grew from 91 to 93 and 97 to 99 modules, respectively. All
variants retained the same public statements per graph. Hand-directed
and generated objects had different hashes.

Eight counterbalanced rounds × two graphs × two kernels × four observations
gave 128 full replays. The workers used cores 3 and 4, one per kernel.
Each round compares both candidates with the mean of two stock checks.
Positive percentages below mean lower CPU cost. The stock gap is the
median relative difference between stock duplicates, a noise indicator.

| Client | Kernel | Hand saving | Generated saving | Stock gap | Recovery | Generated wins |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Instruction table | new | 11.52% | 11.27% | 0.37% | 98% | 8/8 |
| Linked theorem | new | 9.58% | 9.22% | 0.72% | 96% | 8/8 |
| Instruction table | proved | 1.73% | 2.27% | 0.24% | 131% | 8/8 |
| Linked theorem | proved | 1.11% | 1.40% | 0.78% | 126% | 8/8 |

The bounded generator cleared the 80% recovery screen in all four cells.
Recovery divides two median fractional savings. On the proved kernel the
small denominator amplifies noise. These ratios establish no advantage
over the hand-directed code. Generated replay wall savings were 11.30%,
9.21%, 2.27% and 1.40% in table order. Peak RSS fell 10.76% and 9.72% on
the fast kernel and **rose 4.07% and 4.31%** on the proved kernel.

### Net CPU after setup

[The model](ECONOMICS.md) charges cold generation, compilation, isolated
audit, export, the additional codec proof and the difference in client
construction and checking. Each row assumes a single client and charges
the full module preparation. Replays use measured pairs. The horizons
and rebuild are projections using a single preparation observation per
route, with each rebuild paying the same setup cost again.

| Generated client | Kernel | Extra setup | Break-even replays | 10 replays | 100 replays | 100 with one rebuild |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Instruction table | new | 12.81 s | 90 | −52.68% | +1.16% | −7.72% |
| Linked theorem | new | 12.98 s | 92 | −44.42% | +0.69% | −6.79% |
| Instruction table | proved | 12.81 s | 315 | −46.54% | −4.64% | −10.93% |
| Linked theorem | proved | 12.98 s | 394 | −37.15% | −3.93% | −8.93% |

The next experiment should reduce cold preparation and measure how many
clients and edits actually share it. The [archived profiles](profile/README.md)
also point to repeated list append and length work. Investigate these
call sites before expanding the language. Keep timing kernel replay
separately from complete builds.

[Manifest](results/manifest.json) · [Run](results/run.json) ·
[Fast trials](results/new.jsonl) · [Proved trials](results/proved.jsonl) ·
[All medians, resource costs and scenarios](results/economics.json)

## Reproduction

Use the [pinned Rattle checkout](../../../WORKFLOW.md), Python 3.10+ and
GNU time on Linux. From the Mixie root, check the archived inputs and
math, then exercise the generators, laws and negative controls.

```sh
make -C mir check-derive-results
make -C mir test-derive-antt
```

For a new paired run, choose a fresh directory, with at least two CPUs
available for timing. The last command checks the new archive.

```sh
export DERIVE_WORK="$PWD/out/derive-run"
make -C mir source-derive-antt
make -C mir bench-derive-antt
make -C mir check-derive-results DERIVE_RESULTS="$DERIVE_WORK/results"
```

The archive checks consistency with the reviewed inputs and recorded
verdicts. Rerunning the stock kernels requires the separate source build.
The [independent ABI trial](independent/README.md) has its own reproduction
steps. Related Linear work is [RIV-191](https://linear.app/river000/issue/RIV-191)
and [RIV-192](https://linear.app/river000/issue/RIV-192).
