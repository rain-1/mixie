# Checked segment certificates (RIV-132)

A certificate describes, segment by segment, what a lowered routine does between
cutpoints. A checker written in AnTT runs the routine's instructions
symbolically and accepts the certificate only if every step is accounted for.
The checker is proved sound once, against `MirSem.step` with the `Heap` memory,
so an accepted certificate yields concrete transitions. Solvers only *propose*
certificates.

Two pilots: `emitter::charge` (one segment, a branch) and `analysis::merge`
(a loop over register slots, with a shortcut jump).

## Replay

From `mir/`, with the toolchain of `rattle/antt` built (`make tools`):

    make check-segcert      # includes: antt check --no-cache sol/bootstrap/segcert/src
    make source-segcert     # includes the three scripts below

    export PATH="$PWD/../../rattle/antt/target/release:$PATH"   # for the scripts run by hand
    cd sol/bootstrap/segcert
    python3 -B check.py         # fresh cache, named theorems in both kernels
    python3 -B differential.py  # the theorems against `Machine`
    python3 -B controls.py      # negative controls

The three scripts launch `antt` and `antt-core` by absolute path with no executable
search directory. Replay has no solver import or solver invocation.
The first script reports each named theorem's dependency count, native use and
axiom audit separately for the proved and new stock kernels.
Expected last lines (times vary):

    PASS both kernels replayed the package; 24 named theorems, axioms: none
    PASS Machine, MirSem and the pilot theorems agree; 217 claims replayed in both kernels
    PASS all controls in 20 s

## Pinned inputs

* `../instrtable/pinned/s.bin`, SHA-256
  `b123d384fbe714d82b7e675e69585b4f89b07356185c8312b596b3a115d6b560`, through
  `InstrTable` (RIV-128), `../mirsem`, `../heap` and `../corecalls`.
* `../lowering/machine.py`, the model the theorems are compared with.
* AnTT from the sibling `rattle` checkout (verified at `3237c149`), with the
  `nat` native extension.
* The three certificate modules' data is in `src/Pilot/*Cert.antt`.

## The certificate

| part | meaning |
| --- | --- |
| cutpoint (`SState`) | symbolic slots and array blocks at a program counter, and linear facts that hold there |
| `t-ret` | after `n` instructions the routine returns this value and leaves this memory |
| `t-cut` | after `n > 0` instructions it is at cutpoint `j` under a substitution; the facts of `j` are proved |
| `t-split` | a branch, with one arm for each side |
| `a-live` / `a-dead` / `a-missing` | the arm is covered; contradicted by a checked combination of facts; or absent, which is always rejected |
| evidence | `(fact, multiplier)` lists: the checker only adds them up and compares |

Every bounds check and every strict `add`, `sub` and `mul` the run meets has to
consume evidence, and a segment must use all of its evidence. `certified` also
compares each instruction's operation and operands with the producer table.
The source byte offsets are metadata. Replay executes the producer-table code.

## What is proved

| theorem | statement |
| --- | --- |
| `Replay.replay-sound` | from any state satisfying an accepted segment's cutpoint, the machine reaches the return or the next cutpoint the certificate names, over any surrounding memory and call stack |
| `Replay.never-faults` | with an empty call stack, from any valid cutpoint state of an accepted program the machine does not fault, after any number of steps (loops included) |
| `Charge.charge-paid` | `amount ≤ c`: 10 steps return `true` and leave `c - amount` |
| `Charge.charge-refused` | `c < amount`: 5 steps return `false` and leave `c` |
| `Merge.merge-safe` | every call satisfying `Call` never faults, after any number of steps |
| `Merge.fresh-returns` | if also `words[off + (1 + 2·regs)·target] = 0` and `regs ≤ dst`, the call returns `true` after some number of steps |

`Replay.replay-sound` uses `Replay.tree-sound`, which uses
`Sim.run-sound` for straight-line execution and `Facts.refutes-sound` through
`Replay.arm-sound` for excluded branches. The charge theorems use
`ChargeCert.replayed` and `Replay.replay-sound`. The merge safety theorem uses
`MergeCert.replayed` and `Replay.never-faults`, and the fresh-return theorem
uses `FreshCert.replayed` and `Replay.replay-sound`.

The two charge theorems hold over any surrounding memory and any call stack.
`Call` states what a caller of `merge` must supply: the slice lies in its array,
both rows lie in the slice, and every scalar and word is below `2^64`.

## Size and time

Measured by `check.py` on the shared 15 GiB build machine, dependencies cached.
"Core" is the checked core term size. A theorem module's time includes checking
its certificate module again.

| module | time | source | core | segments | multipliers | refuted arms |
| --- | --- | --- | --- | --- | --- | --- |
| checker and soundness proof | 2.5 s | | | | | |
| `ChargeCert` | 0.13 s | 2762 B | 35189 B | 1 | 1 | 0 |
| `Charge` (theorems) | 0.8 s | 5468 B | 81673 B | | | |
| `MergeCert` | 0.2 s | 25137 B | 50097 B | 2 | 371 | 0 |
| `FreshCert` | 0.15 s | 19471 B | 49630 B | 2 | 116 | 2 |
| `Merge` (theorems) | 0.35 s | 16596 B | 162912 B | | | |

Each kernel independently replays the package's 8314 items. The script prints
the time for each replay.

## Failing controls

`controls.py` first admits the unmutated package, then applies one edit at a
time. For example, replacing the first `a-live` arm of `ChargeCert` by
`a-missing` makes `replayed` fail with `TypeMismatch`. The groups are:

* 26 false certificates: missing arms, invented contradictions, wrong stores and
  return values, wrong or unused evidence, a cutpoint reached in no step, a
  missing segment, and code that does not match;
* 4 false theorem statements;
* 8 weakened checkers, each of which breaks the soundness proof;
* 4 tampered core texts, refused by both stock kernels.

## Regenerating certificates

Not part of replay. `witness.py` uses `../producer7/symbolic.py` to find feasible
paths and z3 to find multipliers, and writes `src/Pilot/*Cert.antt`;
`witness.py --check` compares with the committed files. It needs
`../producer7/requirements.txt`. Nothing it produces is trusted.

## Assumptions

* The semantics is `MirSem` over the `Heap` model, running the pinned
  instruction table. Nothing here is a statement about native code. Agreement
  with `Machine` is tested on samples, not proved.
* The `antt` and `antt-core` kernels and the `nat` native extension are trusted.
* The checker covers a fragment: strict `add`, `sub`, `mul`; unsigned `eq`, `ne`,
  `lt`; widening and checked casts; slice extraction; load, store, address-of;
  `goto`, `branch`, `return`. It refuses calls, allocation and everything else.
* The theorems' premises are what they state; no caller has been shown to
  establish `Call`.

## Not covered

Termination of `merge` in general (only the shortcut case above), and the memory
`merge` leaves behind: `merge-safe` and `fresh-returns` do not specify it.
Segments that call other routines, and composition with the `corecalls`
summaries.
