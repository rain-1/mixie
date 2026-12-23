# Verified constant propagation on executable Words modules

[The optimizer](mvp/analyze.word) is a 13-function Words program.
It reads the [same encoding as the inspector](REFLECT.md), tracks
constants through branches and loops, and emits another module.
Its first client is its own executable representation. The second
generation analyzes the other clients.

There are two ways to reproduce the experiment from the repository root.
Use the [MIR tools](README.md#reproduce) and GCC on Linux x86-64.

```sh
make -C mir abstract-test
make -C mir abstract SOURCE=mvp/abstract/join.word BUDGET=3
```

The first command writes `out/abstract/report.txt` and separate AnTT
projects. See `self/src/Lib.antt` and `agree/src/Lib.antt` under that
directory for the actual input, returned words, emitted MIR and proofs.
The second command accepts another Words file, with paths relative to
`mir/`. It writes `out/abstract/custom/verified.json` only after both
kernels accept the input and output certificates. Its `client/` directory
contains the generated proof, C rendering and shared library. The command
builds the supplied client without calling its entry point.

## A decision that requires a join

In [join.word](mvp/abstract/join.word) the first test is dynamic.
Both normal predecessors establish the same fact about local 5.

```python
if x == 0:
    k = 7
else:
    k = 7
if k == 7:
    result = y + 1
else:
    result = y + 99
return result
```

Here is the residual MIR in pseudocode, including the comparison register.

```text
flag = (x == 0)
if flag then k = 7 else k = 7
flag = (k == 7)
result = y + 1
return result
```

Changing the second assignment to 8 keeps both choices. With `x=9, y=5`
the answer changes from 6 to 104. Giving the changed input the original
output certificate fails the agreement check.

## What is proved

**The reference transformation is universally verified.** For every
analysis budget, Rattle body, context and list of local types,
[AIAnalyze.exact](src/AIAnalyze.antt) proves the following equality of
functions on arbitrary initial locals.

```text
run_body c types p = run_body c types (optimize budget p)
```

The equality covers the full effect tree. Calls and their replies,
reservations, reads, writes, faults and silent steps are observable here.
A loop can run forever. The budget limits analysis only. The pass returns
an unsupported body unchanged.

* [AIState](src/AIState.antt) gives each reachable local a known u64,
  a Boolean or no fact. An unreachable normal continuation is a separate
  state. `left` and `right` prove that a join holds on both incoming edges.
  `weaken` turns a successful executable subset check into implication
  between predicates on Rattle locals.
* [AITransfer](src/AITransfer.antt) proves copy, immediate, wrapping
  addition and multiplication, and four unsigned comparisons. Other
  assignments, loads and calls forget their destination. Stores preserve
  local facts. There are no facts about heap contents. The proof follows
  Rattle's type checks and handles every possible memory and call reply.
* [AITrace](src/AITrace.antt) constructs a single tree whose normal returns
  carry proofs of the outgoing facts. Erasing those proofs gives both
  executions. [AIPlan](src/AIPlan.antt) uses the normal returns for
  sequencing, keeps break and return distinct, and splices only the
  selected arm when a test is known. A selected return skips the suffix.
* [AILoop.invariant](src/AILoop.antt) uses uniqueness of Rattle's generated
  trees to commute erasure with unbounded iteration. The solver tries the
  incoming state as a header and joins in the back edge on each retry.
  It accepts H only if both `entry ≤ H` and `back(H) ≤ H`. The chosen
  iteration body carries its own proof. Exhaustion keeps the original
  loop. After a loop all facts are forgotten. The structured loop guard
  and the internal divide-by-zero guard of the modulo macro stay in place.
* [AIProgram](src/AIProgram.antt) lifts the equality to whole function
  tables, including recursive calls. For **any** two streams accepted by
  `Checked`, both decode successfully and the entire compiled output table
  equals the reference transformation of the compiled input. `install`
  proves identical possible outcomes and event lists for every invocation.
  [AIChain.replay](src/AIChain.antt) transports finite machine executions
  in both directions between the same states, including memory and history.

**The executable implementation uses translation validation.**
For each installed result the kernels check the exact returned stream
against the reference. This establishes semantic preservation even if the
producer contains a bug. For the analyzer itself the proof covers all
subsequent Rattle inputs. Each new optimization still needs validation.
There is no general proof yet that running the 13 Words functions on
every admitted input produces a candidate accepted by the reference.
The driver, text frontend, C renderer, GCC and measured executions are
outside the theorem. A failed check blocks installation.

## How the Words program works

The caller supplies a validated module and its length. The walker reads
postfix syntax backwards, so an instruction is visited before its
continuation. Numeric fields and operands come directly from the image.
The walker writes backwards into a disjoint region. A folded test uses
the existing Words comparison opcode with dummy destination 1 and
selector 0. [Admission](src/ReflectCheck.antt) allows this standalone form
and still reserves scratch locals 3 and 4.

| Arena word indices | Purpose |
| --- | --- |
| 1 through 16,000 | Read-only input prefix |
| 16,384 through 16,390 | Output cursor, budget, operand validity, error, counters and visit limit |
| From 16,400 below 32,768 | Frames of 128 words with separate validity bits and payloads |
| 32,768 through 65,535 | Output suffix ending at 65,536, exclusive |

For a dynamic branch, the two arms start with the same state and the
fallthrough states are merged. A return or break contributes no facts
to that join. Each speculative loop iteration writes a candidate body.
A failed header check rewinds the cursor. Exhausting the budget copies
the original body. The per-loop limit is 0 through 16. The walker also
bounds simultaneous state frames and allows 65,536 calls to `walk`.
Resource failure returns zero. The host supplies stack space and validates
the syntax before running the walker. AnTT resource limits can also stop
a build. These checks do not establish termination or memory safety of
arbitrary client programs.

## Self-application and regressions

An initial implementation without a fixed configuration retained all
43 branches in its 2,414-word image. We then made collection of analysis
round counts a compile-time option and added resource and control-flow
checks. The final implementation has 51 binary branches. The assignment
to `metrics` is outside the retry loop. The comparison is inside. It can
be eliminated only if the fact survives the back edge.

| Configuration | Encoded words | Binary branches | Observed result |
| --- | ---: | ---: | --- |
| Collect round counts | 2,743 → 2,743 | 51 → 50 | Keeps counter updates, reports 11 trials on itself |
| Disable round counts | 2,743 → 2,715 | 51 → 50 | Omits the counter updates and returns the same client images |

These are separate input programs with separate proofs. Each generated
`fixed` theorem checks that a second reference pass gives the same MIR
table at budget 3. The rebuilt counting analyzer also processed its
returned image and reproduced the exact bytes. [Repeated execution](BRANCHES.md)
proves this for every subsequent generation of the counting analyzer
at budget 3. This is configuration specialization. No wall-clock
speedup is claimed.

The [tests](mvp/abstract.py) exercise both join outcomes, a loop that
loses its entry fact on the second visit, a stable loop, zero and
exhausted budgets, a callee that overwrites shared memory, an unreachable
load, an early return, and a break under a constant loop guard. The
six-function evaluator retains its 1,208 words and produces the expected
pair. [AIChecks](src/AIChecks.antt) independently checks the invalid load
on an empty memory and the local proof obligations. Negative tests reject
a missing back-edge obligation, a fabricated entry fact, deletion of a
flag write, an identity result where the reference rewrites, and a
certificate from the wrong client.

## Verified implementation and next proof

[The frame contracts](FRAMES.md) cover the actual MIR of `clear`,
`clone` and `merge` on all fitting, disjoint, represented frames.
They connect dense memory to `AIState.Valid` and prove that the changed
bit is zero exactly when the back edge passes the reference subset check.
The generated proofs instantiate the contracts before and after
self-application.

[MIRSearch](src/MIRSearch.antt) now proves the full traversal with a
one-bit loop solver. Generated installations check both solver outputs.
The [direct proofs](STACK.md) cover copying, subtree boundaries, operand
widths, the loop decision, cursor rollback and the exhaustion suffix.
The [recursive execution theorem](EXECUTION.md) covers successful runs
of the entire optimizer. [Abstract transfer](OPTIMIZER_TOTAL.md)
now derives the reference successor on every admitted instruction.
For straight-line bodies and [nested dynamic branches](BRANCHES.md)
the complete optimizer execution follows from the input checks. The
nested regression covers an overwrite of the first arm's state in the
old implementation. [Known tests and live loops](CONTROL.md) now
have entry proofs for eligible children. The [mixed theorem](MIXED.md) supplies
these children by induction, then proves execution and exact readback
through the whole table. Universal agreement between the packed
planner and the semantic pass remains open.
