# RIV-37 executable dependency analysis

[Agreement.admitted-agreement](src/Agreement.antt) proves that the decoded
result of the emitted Rattle MIR analyzer agrees with the existing
`Mixer.DP.analyze` on every fitting Words-admitted singleton. The theorem
quantifies over the source, admitted table and capacity. Admission uses the
existing [MIRFront.Admitted](../../src/MIRFront.antt) contract for exact
recompilation. The only other premise is [Fits](src/Agreement.antt), which
checks event count and affine magnitude. [Agreement.admitted-entry](src/Agreement.antt)
also gives the exact raw return word and frame reservation in Rattle's
`enter` tree.

## Source and executable semantics

[Codec](src/Codec.antt) converts lexical blocks to a forward event tape.
Each assignment that can produce an affine fact gets a producer ID. The
initial IDs represent unknown, input 1 and input 2. A move copies the first
operand fact. Addition and subtraction propagate a coordinate only when
the first operand is affine and the second is a literal. Loads and other
arithmetic clear the destination. A self-call records both argument facts
before it clears its destination.

Branches visit their left and right arms in order, each with the incoming
environment. The continuation starts with unknown facts for every local,
including the original coordinates and locals with equal facts in both
arms. Stores, loops, exits and foreign calls stop collection in their own
lexical block. The surrounding branch still visits its other arm and
continuation. The analyzer inspects loop syntax without running the loop.

[Mixer.DP](../../src/DP.antt) appends an unknown pair at a barrier. The
executable records a barrier bit and keeps it through subsequent rows.
[Source.collection](src/Source.antt) relates the actual DP collector to
the producer history and an ordered proof trace that includes a synthetic
unknown edge at each barrier. [TapeProof.finish-order](src/TapeProof.antt)
shows that a barrier makes this trace unselectable. [Agreement.selector](src/Agreement.antt)
then connects the offset tests and the ordered two- and three-edge patterns
directly to DP's selector. The DP helper export commit
`0dfddc1ff5c148e7d63a53f4fe5b7be104cbc3ea` changes visibility only.

The raw return word preserves diagnostic information. Projecting an
explicit unknown onto the DP API yields `decline`.

| Code | Decoded result |
| --- | --- |
| 0 | Unknown dependencies or no matching schedule |
| 1 | Reverse suffix scan |
| 2 | Rolling grid row |
| 3 | Rolling grid row with a saved diagonal |
| 4 | Unknown due to an unsupported barrier |
| 5 | Unknown due to event capacity or affine magnitude |

For example, the admitted [store and loop cases](src/Examples.antt) return
4 and DP declines. The store occurs after two recognized grid edges.
The admitted `wide-grid-code` has a dead literal of `2^32`. DP still
selects a grid, while the analyzer returns 5 even though the tape fits
within twelve events. Paths also selects a grid in DP and returns 5 at
capacity eight because its tape takes nine events. The fitting premise
accounts for both resource differences. The generic
[over-events and over-affine theorems](src/Agreement.antt) cover the two
ways a source tape exhausts its budget.

## Resource bounds

The packet has one saturated event-count word followed by four u64 words
per row. The row contains the opcode, the two producer IDs and the literal.
Unused rows are zero-padded. The capacity limits the number of visited
rows. The host rejects capacities outside 0 through 24 and defaults to 12.
The theorem uses the more general bound `capacity + 3 < 2^64` to keep the
event count and producer IDs exact. Unresolved producer IDs in raw tapes
read as unknown.

Each materialized literal and each nonnegative affine offset component
must stay below `2^32`, including facts that end up unused. The codec
saturates larger literals at `2^32` so they reach the analyzer as explicit
budget failures. The MIR adds two bounded components in u64 before
checking the updated magnitude. The edge accumulator saturates after
four calls. Event and affine exhaustion take precedence over a barrier.

The generated function uses 404 word slots at capacity 12 and 596 at
capacity 24, plus one Boolean scratch slot. Operand lookup scans earlier
producers, so the generated code and worst-case instruction count grow
quadratically with capacity. Host admission and encoding traverse the
source outside the analyzer's execution budget.

[Machine](src/Machine.antt), [Circuit](src/Circuit.antt) and
[Simulation](src/Simulation.antt) connect the generated instructions to
the tape fold in Rattle's denotation. The result is a schedule proposal.
[DPInstall](../../src/DPInstall.antt) still supplies installation authority.
The proof models the frame reservation request. The C renderer, GCC and
physical frame allocation are outside the theorem. Input scope is the
Words fragment recognized by MIRFront, which includes canonical calls,
branches, stores and loops. Compiler-emitted functions with additional
storage scopes require normalization before admission.

## Replay

Run from the Mixie worktree root with GCC and the sibling pinned at
Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`. See the
[MIR workflow](../../WORKFLOW.md) for tool setup.

```sh
mkdir -p out/tmp
export TMPDIR="$PWD/out/tmp"
make -C mir doctor
make -C mir ten-dp
python3 -B mir/sol/mir-analysis/replay.py
python3 -B mir/sol/mir-analysis/run.py mir/ten/paths.mir
python3 -B mir/sol/mir-analysis/run.py mir/ten/paths.mir --capacity 8
```

The replay uses a fresh cache and both AnTT kernels with the pin's native
natural, character and string extensions. It requires a named empty axiom
report for each selected conclusion. The runner compares the output
against DP whenever the admitted input fits and reports explicit exhaustion
otherwise. The replay retains the Mixie and Rattle revisions, kernel
statements, mutation diagnostics, printed MIR and native results under
`out/sol/mir-analysis/`.

Direct reductions of the Rattle denotation exercise calls, loop and store
barriers, capacity zero, Paths and Delannoy. Native execution compares 16
fixed packets and 4,096 generated tapes against an independent Python
oracle. It also checks all 11 recurrence inputs at capacity 24. The fixed
cases include arm isolation, join invalidation, call destination
invalidation and an otherwise recognizable grid exceeding the affine
budget. The replay mutates arithmetic lowering, join handling, the
capacity comparison and self-call event generation in isolated scratch
projects. A separate emitted-C arithmetic mutant must disagree with all
three positive schedules.
