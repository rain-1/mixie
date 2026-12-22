# Simultaneous abstract-state transfer in Mixie

A transfer computes what the optimizer knows after one step of a loop.
Every right-hand side must see the **same old vector**. Otherwise a swap
of two slots starting at `[true, false]` would yield `[false, false]`.
That mistake can make the optimizer remove a branch the program needs.

Mixie now compiles a whole update list into **one reusable tree program**.
Both the recurrence compiler and the 55-program dynamic programming suite
use that program to advance facts during analysis and schedule construction.

## Run it

With the [Rattle toolchain](README.md#reproduce), run from the project root.

```sh
make -C mir transfer-test
make -C mir recurrence-test
make dp-test
make -C mir verify
```

The [transfer test](mvp/transfer.py) checks the generated certificate
with both AnTT kernels, runs four rejection tests, and writes
`out/transfer/report.txt`. Inspect `out/transfer/src/Lib.antt` for the
linked MIR and the closed proofs. The report reads the returned blocks.

| Program | Initial facts | First application | Second | Third |
| --- | --- | --- | --- | --- |
| Swap | T F | F T | T F | F T |
| Three strides | ? T T ? ? | ? F T ? ? | ? F F ? ? | ? F F ? ? |

A question mark means unknown. The swap cycles. In
[three-strides.rec](dp/examples/three-strides.rec), the two flags say
whether two suffixes are empty. They stabilize after two steps. The
three numeric slots remain unknown. The second and third results have
different handles and equal contents. Tests also check that a budget
of one falls back to the original scan, while two permits specialization.

## How the transfer works

[TransferData](src/TransferData.antt) encodes facts and updates as
pair lists. A Boolean is a branch key that either matches or misses
the constant `arg`. Unknown is `arg` itself. The existing `select`
instruction returns `arg` for a missing key or malformed pair.
This gives a three-valued conditional without extending the evaluator.

* A static path of length i takes i tails of the old vector. A slot read
  takes the head, yielding unknown beyond the end.
* A conditional computes the test fact and the pair of arm facts, then
  selects with the test. An unknown test stays unknown even if the arms
  agree, matching the reference analysis exactly.
* Arithmetic, numeric literals and non-slot references are opaque. Quoted
  payloads preserve their syntax for round trips.
* The update-list constructor pairs each resulting fact with the rest of
  the new vector. No operation writes into the old vector.

The [program T](src/Transfer.antt) is a closed term in the same language
as M. Its static input is the syntax of the updates. Its dynamic input is
the old fact vector. Seeds supply the initial facts separately.

```text
generator   = interpret M M M
compiler    = run generator T
program(p)  = run compiler (updates p.updates)
transfer(p,f) = unpack (run (program p) (vector f))
```

## What is proved

For every plan p and finite fact vector f, even with mismatched lengths,

```text
run (program p) (vector f) ≡ vector (Phases.next p f)
transfer p f               ≡ Phases.next p f
Valid m f s                → Valid m (transfer p f) (step m p x s)
```

The last line holds for every arithmetic model m, concrete state s
and input item x. A known slot must agree with the concrete Boolean.
An unknown slot makes no claim.

| Proof | Scope |
| --- | --- |
| [TransferData.vector-ok and updates-ok](src/TransferData.antt) | Exact readback of vectors and full update syntax, including nested conditionals and opaque operands |
| [Transfer.simultaneous](src/Transfer.antt) | All expressions use the same old vector, independently of both dynamic child results |
| [Transfer.generated, correct and sound](src/Transfer.antt) | The three statements above for the bootstrapped compiler |
| [TransferSelf.identical and compiled](src/TransferSelf.antt) | The self-specialized branch analyzer can first prune T at each syntax node and emit exactly the same residual. Executable static branch instructions disappear. Dynamic selects remain |
| [TransferOptimize](src/TransferOptimize.antt) | For every search budget the schedule and emitted MIR syntax equal the reference version. Answers and the upper bound on condition evaluations carry over |
| [TransferRead.universal](src/TransferRead.antt) | Every accepted linked denotation replay with represented code and input in residual mode returns a block and handle from which Rattle loads recover exactly the expected vector |

[The DP certificate generator](dp/proof.py) uses `TransferOptimize.optimize`.
Each generated certificate checks its result and cost against the original
plan. [Bounded search](SEARCH.md) and the recursive transfer run as
Mixie tree code. [Expression rewriting and profitability](REWRITE.md)
also run in Mixie. AnTT assembles the schedule from these results.

## Evidence from packed Rattle MIR

[TransferPack](src/TransferPack.antt) constructs the initial words and
representation proofs in AnTT. It checks cursor and descriptor bounds,
keeps existing trees live, and rejects unsupported nodes. The tree
theorems allow arbitrary naturals. A packed input must fit the arena and
its descriptors, including 24-bit label payloads.

[TransferRun](src/TransferRun.antt) starts with 122 words. Two calls
bootstrap M and generate a compiler for T, with one checked mode store.
Two independent continuations of that compiler state each compile a
plan and run it three times. Each iteration passes the returned root
and memory to the next call without repacking. No intermediate program,
vector, trace or handle is supplied by Python.

[TransferProof](src/TransferProof.antt) preserves the old code across
allocations and identifies the new tree in each returned block.
All ten calls carry an accepted cursor, a bounded single-threaded Rattle
machine execution with at most 49 caller entries, and a separate abort
path if the initial frame is denied. [TransferChecks](src/TransferChecks.antt)
proves six observations through byte loads, including the end markers.
The negative tests change the swap result, claim an early fixed point,
reuse a stale input handle and assert the wrong second vector.

The general replay theorem assumes a represented input and a successful
accepted return. The ten concrete executions establish existence for
these examples. Each invocation starts a fresh thread on the indicated
block. A continuous MIR driver, initial placement, general resource bounds,
and [the lowering and native backend](RECURRENCE.md) remain open.
The 55-program suite executes the generated tree transfer in AnTT.
The packed machine demonstration covers the two cases above.
