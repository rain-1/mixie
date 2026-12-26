# Do reusable Mini-AnTT definitions speed up real proof clients?

**Keep stock checking as the default.** On this workload even a fully warm
artifact cache increased the median paired CPU cost by 19.4%. We saw no
break-even at the observed cold and warm costs. The experiment exercises
complete checks of a fixed client package. It does not measure a full
Rattle build or install a different verifier.

## What the clients actually check

The [input](../../mir/sol/bootstrap/instrtable/pinned/s.bin) is the
54,072-byte linked producer image. The [driver](workload.py) reads windows
of up to 16 bytes at offsets 0, 32, 48, 96, 512, 4,096, 54,061 and 54,072.
These cover header words, data, a truncated second word and EOF. It emits
four AnTT modules that import project definitions.

| Module | Original function | Statements |
| --- | --- | ---: |
| Chunk | `InstrTable.Checksum.word-at` at indices 0 and 1 | 16 |
| Header | `InstrTable.Image.word` at indices 0 and 1 | 16 |
| Pair | `InstrTable.Image.words` for two words | 8 |
| Size | `InstrTable.Bytes.length` | 8 |

The stock route computes reference answers with Python and checks each
equation by reflexivity. The staged route runs a fresh Chez process, loading
or compiling four separately checked definitions. Two fixed-offset readers
share the [decoder](../proofs/value-le.scm). The independent length function
gives a separate edit control. The staged route compares all answers with the
reference and uses [word lemmas](Word.antt) to prove the same word statements.
Length still uses reflexivity. Both routes require stock elaboration and
dual-kernel replay of every named claim with no axiom dependencies.

The four additional staged laws relate the rendered decoder to `value-le`
and its applications to each word reader for arbitrary natural lists.
The word proofs use stock slicing. They do not prove the Scheme implementation
of slicing, the specializer or the disk cache. Freshly checked endpoints bind
the actual answers to their original clients. The [tests](test.py) reject a
wrong answer on both routes and after fallback. A separate control rejects
an incorrect word index. Fallback is allowed during candidate preparation.
A failed stock proof is final.

## Four paired rounds on kbld.uk

[Raw records](../results/client-bench.json) include claims, input identities,
per-definition CPU costs, cache hits, resident memory and client statements.
The two time columns are separate medians in milliseconds. The percentage is
the median of the four paired CPU ratios minus one.

| State | Stock CPU | Staged CPU | CPU change | Definitions compiled |
| --- | ---: | ---: | ---: | --- |
| Cold | 2,887 | 3,004 | +4.0% | All four |
| Warm | 542 | 646 | +19.4% | None |
| Decoder edit | 614 | 692 | +13.0% | Decoder and both readers |
| Length edit | 589 | 703 | +19.3% | Length only |

Each round starts with empty application caches and reverses the order of
the two routes relative to the preceding round. The OS page cache is left
alone. Both warm elaborators reuse all 45 dependencies and all their own
modules. Both kernels still check the proof exports. The two successive
edits replace zero with zero plus zero in the empty case of `value-le` and
then `length` in a scratch copy of Bytes. This exercises changed source
identity while keeping the observations identical. The original source
tree is untouched.

The [timer](bench.py) covers project preparation, interpreter startup on
the staged path, module lookups, checks, linking, execution, AnTT checking
and replay. It excludes benchmark driver startup, cleanup and preparing the
fixed decoder rendering in `mini-suite`. CPU includes child processes. Each
RSS figure is the largest individual Linux high-water mark, including the
driver and children. Median cold RSS was 112.2 MiB stock and 113.8 MiB
staged. Warm RSS was 56.4 and 56.6 MiB respectively.

The four raw residuals total 3,533 bytes. Cold Mixie generation took about
9 µs in total, versus 6.25 ms for Chez evaluation and linking. On a warm
run, lookup and structural validation alone took about 0.74 ms combined.
The cache removes little of the measured work. This comparison adds a
separate process and extra laws while the stock kernel still verifies every
claim. It cannot isolate the cost of one of those factors by itself.

The next useful experiment would keep one process alive, reuse linked
functions across many inputs and separately time proof construction,
conversion and replay. Retain the same failure controls and require a
net saving including preparation before promoting any change.

## Reproduce

Use the [pinned checkout and prerequisites](../README.md) from the repo root.

```sh
make mini-persistent mini-clients
taskset -c 3 make mini-client-bench
python3 -B mini-antt/clients/bench.py --report out/mini-antt/client-bench.json
```

Choose an available CPU in place of 3 on other machines. The benchmark
checks its answer vector, paired statements, cache transitions, kernel
reports and order before publishing results.
