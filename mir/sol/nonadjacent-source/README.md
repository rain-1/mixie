# Nonadjacent from borrowed-slice Rattle source

[nonadjacent.rt](nonadjacent.rt) accepts an immutable `&[u64]` and scans
from right to left. At the loop head, `next` and `after_next` are the
optima of the suffixes starting at `index` and `index + 1`. The two
empty suffixes start at zero. Each step computes the maximum of skipping
the current element and taking it together with the optimum two positions
ahead. The scan reads each element once, uses constant auxiliary storage,
and returns zero for an empty slice.

The addition uses Rattle's checked integer arithmetic. If the
mathematical optimum fits in a `u64`, every candidate computed along the
scan also fits, since it is the sum of an admissible subset of the input.
An overflowing candidate faults. The length and indexing operations use
the stock `core` borrow representation. At the pinned revision,
`core::slice::RefSlice` holds a `NonNull<T>` start and a `usize` length.
The source relies on Rattle's slice lowering for both operations and
uses no caller-supplied arena pointer.

## Reproduce

From the repository root, with the production Rattle binary at
`.tools/rattle` and a clean sibling Rattle checkout at the revision
in [the MIR workflow](../../WORKFLOW.md), run

```sh
python3 -B mir/sol/nonadjacent-source/check.py
```

Set `RATTLE_BIN` or `RATTLE_ROOT` to override those locations. The
driver creates a fresh directory under `out/sol/nonadjacent-source/`
and prints its path. It builds the stock core interface and MIR, then
exports `nonadjacent.mir` with production Rattle's `mir` command.
The export contains the library function. Two independently lowered
entry points import that library through its generated interface
and execute the export via Rattle's interpreter:

- [smoke.rt](smoke.rt) checks the empty and singleton cases, examples
  where either taking or skipping wins, and two inputs whose optimum
  reaches the word limit.
- [overflow.rt](overflow.rt) must report `Overflow` in the exported
  function. Its two admissible nonadjacent positive weights add to
  one past the word limit.

The run directory contains the separate caller MIR files, the interpreter
outcomes, and a report recording revisions and artifact digests.

## Library theorem

Run `make -C mir nonadjacent-theorem` with the pinned sibling checkout
and release AnTT tools. [The driver](prove.py) builds stock core contracts,
then checks the annotated function's contracts, theorem and typing.
[The invariant](proofs/Invariants.antt) relates both accumulators to
`Scan.Loop` on the unprocessed suffix and uses the decreasing index as
the termination measure. [The proofs](proofs/Lib.antt) establish the
loop step and the addition bound from `Scan.Safe`. Both kernels replay
the caches and check six named declarations for axiom dependencies.
Returning `after_next` instead must fail the return obligation.
Logs and digests are under `out/sol/nonadjacent-theorem/run-*/`.

This is a library theorem against the stock core contracts. The
[installed scan proof](../nonadjacent-proof/README.md) connects the
same score to maximality and memory preservation under its arena layout
and arithmetic premises. Native compilation of this library and a fresh
proof of the core implementations are outside these checks.
