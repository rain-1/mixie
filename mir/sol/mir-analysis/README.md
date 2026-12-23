# RIV-37 executable dependency analysis

The analyzer is a Rattle MIR function generated once per event capacity.
It takes a word packet at runtime and returns a schedule code. The same
function processes Paths, Delannoy, suffix recurrences, and refusals.
[Codec](src/Codec.antt) converts an admitted MIR function to a forward
event tape. It assigns names to producers and resolves operand references.
[Analysis](src/Analysis.antt) computes the affine facts, treats barriers,
classifies the recursive edges, and chooses the schedule in MIR.

Run from the Mixie worktree root with GCC and the pinned tools from the
[MIR workflow](../../WORKFLOW.md).

```sh
make -C mir doctor
python3 -B mir/sol/mir-analysis/replay.py
python3 -B mir/sol/mir-analysis/run.py mir/ten/paths.mir
python3 -B mir/sol/mir-analysis/run.py mir/ten/paths.mir --capacity 8
```

The runner accepts a trusted AnTT expression of type `List Function`.
It checks singleton admission and exact recompilation with the existing
`MIRFront.Admitted` contract, runs the emitted analyzer, and compares
its returned code against the reference. The commands retain MIR,
kernel reports, and execution logs under `out/sol/mir-analysis/`.

## Fragment and resource model

Input is one canonical function at slot 0 in the Words ABI admitted by
[MIRFront](../../src/MIRFront.antt). The function has the shared arena
pointer and two u64 inputs. Coordinate facts represent each input plus a
nonnegative offset minus a nonnegative offset. Move, addition of a literal
to an affine coordinate, and subtraction of a literal from one propagate
facts. Loads, other arithmetic, and call destinations become unknown.
A self-call records the facts for both arguments before forgetting its
destination.

At a branch the encoder supplies both arms with the incoming producer
names. Their edges are visited in lexical order. The join routes every
local in the continuation through an unknown producer, including locals
whose facts happen to agree in both arms. The reference deliberately
uses the same conservative join as the existing DP recognizer. Stores,
loops, exits, and foreign calls stop their lexical block and set a barrier.
A barrier takes precedence over any recognized dependency pattern. A
loop can therefore be admitted and inspected without solving an invariant
or interpreting its iterations. The C and MIR analyzer executions analyze
the loop or store as input syntax.

The packet begins with the saturated event count, followed by four u64
words per event. The fields are opcode, left producer, right producer,
and literal. Producer IDs start with unknown, input 1, and input 2.
Subsequent IDs identify earlier event results. An unresolved ID reads as
unknown. Literals, copies, affine updates, calls, joins, and barriers
consume tape rows. Unused rows contain zeros. A packet with more rows
than capacity returns budget exhaustion even when the visible prefix
would otherwise select a plan.

| Result | Meaning |
| --- | --- |
| 0 | Unknown dependencies or no matching ordered schedule |
| 1 | Reverse suffix scan |
| 2 | Rolling grid row |
| 3 | Rolling grid row with a saved diagonal |
| 4 | Unsupported barrier |
| 5 | Event capacity or affine magnitude exceeded |

[Result](src/Result.antt) gives the decoded result a sum type with explicit
unknown reasons. A fourth recursive edge saturates the edge accumulator,
since the three recognized schedules require two or three edges. Each
literal used by the affine domain and each nonnegative offset component
must be below `2^32`. The bound on stored facts makes the intermediate
u64 addition exact before comparison to that limit. The encoder saturates
wide literals at `2^32` so they reach the analyzer as explicit bound
failures. The compiled function uses a statically computed number of
word slots and one Boolean scratch slot. Its runtime work is bounded by
the selected capacity. Lookup for an operand scans previous rows in
the generated circuit, so code size grows quadratically with capacity.
The CLI accepts capacities 0 through 24 and defaults to 12. Host
admission and tape construction visit the source and lie outside the
analyzer's execution budget.

This fragment excludes source-language storage scopes and unsupported MIR
constructs. Compiler-emitted `.rt` functions with those constructs need
normalization before admission. The analyzer proposes a schedule.
[DPInstall](../../src/DPInstall.antt) remains the separate source of
installation authority.

## What the proof establishes

[Codec.admitted-agreement](src/Codec.antt) quantifies over each admitted
singleton table and capacity, with no premise about its returned plan.
It equates the actual Rattle `enter` tree of the emitted analyzer to a
frame reservation followed by the reference result.
[Codec.reference-agreement](src/Codec.antt) makes the corresponding
statement for every input tape, including tapes that exhaust capacity.
[Codec.over-budget](src/Codec.antt) states the specific exhaustion
result for a tape one or more events over capacity.

[Machine](src/Machine.antt) checks assignments, reads, arithmetic, and
conditional word selection against Rattle's denotation. A second proof
[lowers word expressions](src/Circuit.antt) and connects the emitted
function to a [numeric tape fold](src/Simulation.antt).
[Legacy](src/Legacy.antt) is the independent reference on the same
source-derived tape. It uses Mixer's `DP.Fact` constructors and an
explicit ordered edge list, computes natural offsets, and checks its
own resource limits. [Facts](src/Facts.antt) and [Policy](src/Policy.antt)
prove the encodings and classifiers agree with that reference domain.
The tape interpreter remains defined when the resource check refuses a
plan.

The universal theorem uses the standalone reference above. The
relationship to the original `Mixer.DP.analyze` on arbitrary source
trees remains open. Its edge collection and plan selector are private
to the shared module. The corpus test proves equality against the
unchanged `Mixer.DP.analyze` for all 11 checked-in recurrence inputs
at capacity 24. The scoped MIR theorem includes the frame request.
Physical frame allocation, the C renderer, GCC, and native execution
remain outside that theorem.

## Replay coverage

The proof replay starts with an empty cache. It uses both AnTT kernels
and the pin's native natural, character, and string extensions. The
driver requires every selected conclusion to have an empty axiom report.
The native replay renders the exact printed MIR body, builds it with
GCC, and compares the return word against an independent Python
implementation that keeps signed edge offsets in a list.

The fixed cases cover Paths, Delannoy, suffix scheduling, loss at a
join, barriers for a loop, store and foreign call, a load, the last
representable offset, one past that offset, a u64 maximum literal,
the empty tape, and event exhaustion by one. Six direct reductions
of Rattle's denotation cover a self-call event, loop and store
barriers, zero capacity, Paths at capacity 9, and Delannoy at
capacity 11. The native run also checks 4,096 generated tapes at
capacity 12 and reuses a capacity-24 function across the 11 corpus
inputs.

The mutations use fresh scratch projects containing copies of the checked-in
sources. Replacing MIR addition with subtraction invalidates the lowering
proof. Carrying the incoming producers past a join invalidates the
join fixture. Reversing the budget comparison invalidates the generic
exhaustion proof. The native arithmetic mutant changes the emitted C
additions to subtractions and disagrees with all three positive schedule
fixtures.

The Mixie base is `f93e15e51625a3184f354fa4a41e021bfde41410`.
The Rattle pin is `3237c1496bb7566637d2bacf51c67d8c984d4e56`.

The capacity-12 function uses 404 word slots. The capacity-24 corpus
function uses 596. Paths uses nine events and returns grid at capacity
9 or greater. The same input returns code 5 at capacity 8. The executable
CLI rejects a Paths table whose declared locals are reduced from seven
extra word locals to zero. The dual-kernel log, timing report, mutation
diagnostics and printed MIR are retained together for each replay.
