# Fresh Rattle MIR codec client

The production Rattle frontend compiled the existing `linked/fixtures/client.rt`
against the real `linked_dep` and core interfaces. The new AnTT obligation
checks that decoding then encoding its 492-byte production MIR returns exactly
those bytes. The fixture calls into its dependency. The AnTT proof covers
serializing one compilation unit. Execution and cross-crate linking are
outside this obligation. This extends coverage within the codec family.

The original decoder returned an error on the separately emitted dependency
MIR, Frog, and the inventory execution crate during compatibility checks.
These inputs were excluded before paired timings. The small accepted input
exercises less codec work than the original five-crate batch.

## Paired replay

Each round used two separately elaborated stock controls and one policy arm,
rotating order on CPU 1. Each sample ran a fresh kernel process with native Nat.
Both kernels audited the same public equation, with zero axioms, in both
stock builds and each specialization build. The generated module laws also
passed both kernels. AnTT rejected the changed expected output at
`check-linked_client`.

Raw replay CPU in milliseconds. Each cell gives stock A / policy / stock AA.

| Round | New with Take and Offsets | Proved with Offsets |
| --- | ---: | ---: |
| 1 | 217.408 / 222.082 / 218.606 | 265.079 / 269.239 / 264.014 |
| 2 | 216.555 / 220.208 / 216.752 | 265.895 / 266.364 / 264.627 |
| 3 | 225.131 / 218.941 / 218.932 | 257.543 / 262.098 / 263.892 |
| 4 | 216.648 / 219.399 / 217.368 | 261.457 / 271.248 / 259.576 |

Against the stock pair mean in each round, the median CPU change was
**+1.37%** on new (median duplicate gap 0.44%) and **+1.15%** on proved
(gap 0.60%). The policies won one and zero rounds respectively. Median
paired wall time rose 1.35% and 1.14%. Median paired peak RSS rose 0.77%
and 10.70%. There is no positive replay saving to amortize on this workload.

The check-and-link stage, including copying prebuilt module objects, took
2.665 and 2.673 CPU seconds for stock, 2.675 for both modules and 2.664 for
Offsets alone. The extra named audit took 0.236–0.240 seconds on new stock
versus 0.249 with both modules, and 0.286–0.293 on proved stock versus
0.300 with Offsets. These are single frontend and audit observations per
build. Common Rattle preparation took 1.739 CPU seconds. Building AnTT
objects from the frozen generated sources took 2.504 CPU seconds for Take
and 2.510 seconds for Offsets. The paired replay figures exclude those
costs, module source generation, linking, elaboration and named audits.

## Reproduction

From the repository root with the reviewed AnTT binaries on PATH, set
`RATTLE_ROOT` to the Rattle checkout and `RATTLE_BIN` to the reviewed
Rattle frontend. Run `taskset -c 1 python3 mir/sol/bootstrap/modular/fresh/check.py
/path/to/new-work-directory`. Keep the result JSON together with the
source and compiler hashes. The Python harness selects the fixed inputs
and reviewed module substitutions and compares the reported statements.
The two stock kernels determine proof validity.
