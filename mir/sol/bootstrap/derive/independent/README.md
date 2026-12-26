# Four-write batching in the Sol bootstrap ABI

The stock [ABI proof](../../abi/src/Lib.antt) defines `commit` by recursion
over its write list. The existing `outside-prefix` and `borrowed-preserved`
theorems use it to reason about locations outside the output region.
The experiment copies that module and exports three private definitions.
Their types and bodies are unchanged. No instruction table or codec
definition enters the proof graph.

[Batch](Batch.antt) spells out four consecutive steps of `commit` and
recurs on the remaining list. It delegates tails of length zero through
three to `commit`. The open `batch-law` proves equality of returned memory
functions for arbitrary initial memory, start address and list. The short
cases reduce by definition. In the full case, unfolding four original
steps yields the same store sequence and updated index, so the proof
uses the induction hypothesis. Both stock kernels [reported no
axioms](law-audit.txt) for the law with the native natural-number
extension enabled.

## Concrete replay

Each client writes distinct numerical values into a constant initial memory
starting at address 20. Both variants check exactly the same named
equalities at every written address and the two immediately adjacent
addresses. Only the implementation used by the shared `result`
definition changes. These are generated closed reduction obligations
on the genuine ABI helper. They serve as a proxy for concrete memory
checks, with no imported production trace or timing of the existing
abstract preservation theorems.

| Writes | Kernel | Stock CPU median | Batch CPU median | Paired CPU change | Stock gap | Batch wins |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 24 | new | 241.68 ms | 242.19 ms | −0.16% | 0.40% | 3/6 |
| 24 | proved | 281.95 ms | 287.34 ms | +0.89% | 0.47% | 1/6 |
| 96 | new | 250.35 ms | 255.00 ms | +1.83% | 0.59% | 0/6 |
| 96 | proved | 296.54 ms | 301.99 ms | +2.11% | 1.10% | 0/6 |

The 24-write change on `new` is smaller than the typical difference
between stock duplicates. At 96 writes, batching lost every CPU
comparison on both kernels. These are whole-graph replays including the
extra batch module and its law. A whole-graph loss does not isolate the
cost of evaluating an individual write.

Six rounds per size and kernel rotate three observations and reverse
the order after the first three rotations. Each observation checks every
object in the client graph using stock `antt-core` with `-j 1` under
`taskset -c 0` on the same Intel Core i5-9400F server. The stock and
batched graphs have 49 and 50 modules. The stock gap is the median
absolute difference between the two stock times divided by their mean.
Paired change compares the batch time to that mean within each round.
These estimates describe the observed trials. They give no confidence
interval.

[Raw observations](observations.jsonl) include CPU time, elapsed time,
peak RSS and verdict output for all replays. They also include the cold
front-end checks of both clients at both sizes and the isolated law
setup. The isolated front-end check took 2.81 CPU seconds, including
the ABI and library dependencies. Its initial two-kernel audit without
printing the dependency report took about 0.52 CPU seconds. These costs
are outside the paired measurements. A wrong stride fails at the
universal equality proof and a wrong numerical expectation fails at the
concrete client proof. Both diagnostics are in the raw observations.

## Review repeat

A [second run](review.jsonl) used the same six-round schedule and included
the `--show` dependency report during the isolated law check. At 96 writes
the batched variant again lost all six rounds per kernel, consuming 2.36%
more CPU on `new` and 1.21% more on `proved`. At 24 writes it consumed
0.30% and 0.51% more, respectively. Neither run supports adopting this
variant. Run `python3 summarize.py review.jsonl` to inspect the repeat.

## Reproduce

Use Python 3, GNU time, Linux CPU affinity with CPU 0 available, and
stock `antt` and `antt-core` on PATH. The runner defaults to the
library in the sibling Rattle checkout. Set `ANTT_LIB` to the
`antt/lib` directory if using another layout. From this directory,
choose a fresh scratch path and capture the run.

```sh
python3 run.py /tmp/abi-derive-replay > /tmp/abi-derive-results.jsonl
python3 summarize.py
```

The summary command reads the committed observations. To summarize a
fresh run, pass its JSONL path to the command.
