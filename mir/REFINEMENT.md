# Packed evaluator refinement

## Plan

1. Give the evaluator's direct Rattle MIR fragment an instruction
   semantics. Normalize the six actual bodies into effects on u64
   words and prove the equations with symbolic parameters. Keep every
   mask, call argument, address and store visible to the proof.
2. Relate live addresses to trees by an inductive representation.
   Check the high and low fields, operand references and cursor.
   Prove frame stores preserve old nodes and allocation extends them.
3. Prove the opcode tests and constructors, then recursive evaluation
   and both folds. Use arbitrary continuations so that a child result
   and all previously live handles survive the next recursive call.
4. Instantiate self-application. Require no supplied expression result
   or final snapshot. Treat exhaustion separately. Recheck the proof
   against the bootstrapped MIR, including a negative test.
5. Identify exactly how byte-level memory events and call frames relate
   to the word semantics. State any remaining assumptions explicitly.

## Reproduce

On the [usual x86-64 Linux toolchain](README.md#reproduce) run

```sh
make -C mir tools
make -C mir refine-test
```

The normal `make -C mir bootstrap-test` includes the universal proofs.
The longer target also checks a **concrete execution of M on itself**
in AnTT. The proof-producing interpreter starts from 24 words, including
the eight header slots. The program, static input and dynamic input all
point to address 23. No output handle or final memory is given to the
interpreter. The build rechecks both kernels with an increased reduction
step limit.

The executable [bootstrap](BOOTSTRAP.md) still produces the reusable
images and compares native execution to the direct runner. Two proof
projects are written under `out/bootstrap/`.

* `src/Lib.antt` checks the self-recompiled table, the symbolic equations
  for that table and the generator, compiler and function images.
* `replay/src/Lib.antt` contains the six MIR functions and checks the
  concrete self-application. It has no snapshot or recorded execution
  trace as an input. Inspect `completed`, `actual` and `upstream` in this file.

## Statement

For the specific six-function MIR table, given a represented program
and inputs, **every successful finite execution in the fragment semantics
returns a handle representing the result of tree evaluation**. The result
is read in the final memory with the same operand pool. Slot 1 selects
`Stage.interpret` when it contains a static handle and `Stage.run` when
it contains zero. The statement is [StageTrace.Refines](src/StageTrace.antt),
instantiated by `universal` in the generated proofs.

The projection theorem `series` takes four executions. They share one
writable block. The only intervening host operation is a checked store
of zero to slot 1 after the first execution. Here `p` denotes a source
program and `i` denotes any interpreter in the tree language.

| Executed call | The theorem derives the represented result |
| --- | --- |
| M on M with static M | `Stage.generator` |
| That generator on i | `Stage.compiler i` |
| That compiler on p | `Stage.mix i p` |
| That residual on x | `Stage.interpret i p x` |

The theorem requires no claim about what the intermediate results mean.
The four executions must succeed. The 24-word AnTT replay establishes
success for the first row. The [30-word example](PROJECTIONS.md)
establishes all four rows under Rattle's denotation for two programs
and three inputs. The original host bootstrap exercises the
first three rows for Words and checks the resulting images separately.

## Proof structure

1. [StageMachine](src/StageMachine.antt) consumes actual
   `RattleLanguage.Syntax.Function` bodies. It substitutes registers,
   evaluates u64 arithmetic, and retains reads, writes, calls and
   returns as ordered effects. It handles the exact operations used by
   this evaluator, including the specific masks and shifts. Unsupported
   syntax yields `bad`. [StageCode](src/StageCode.antt) gives the six
   equations. The generated `matches` proof checks them by definitional
   equality on symbolic arguments. A test redirects a recursive call
   and requires this equality to fail.
2. [StageRep](src/StageRep.antt) relates a handle to its complete tree.
   Each derivation checks a live address, a packed word, and the child
   derivations or payload. [StageNumbers](src/StageNumbers.antt) proves
   the arithmetic laws. [StageStore](src/StageStore.antt) proves that
   the two successful allocator stores preserve all old representations
   and establish the new row. The exhausted branch writes 65,537 and
   cannot give a checked success.
3. [StageMatch](src/StageMatch.antt) handles both forms of key.
   [StageApply](src/StageApply.antt) handles every primitive and malformed
   constructor shape. [StageEval](src/StageEval.antt) threads the proof
   of the first child's result through the second child. Evaluation
   preserves all six environment slots. [StageFold](src/StageFold.antt)
   permits the inner fold to change slots 3–5. [StageMain](src/StageMain.antt)
   permits the outer fold to change all six and proves that the mode
   survives.
4. [StageRefine](src/StageRefine.antt) proves these call contracts
   simultaneously by induction on call depth, then eliminates the
   continuation conditions with an operational derivation. Every
   finite depth is covered. A depth cutoff supplies no derivation of a
   return.
5. [StageBytes](src/StageBytes.antt) proves alignment, containment,
   little-endian decoding of eight bytes and preservation of other
   cells on a store. [StageTrace](src/StageTrace.antt) uses Rattle's
   `perform_memory` to execute each plain access. Induction on the
   trace constructs the word execution and the final memory relation,
   including across calls.
6. [StageReplay](src/StageReplay.antt) builds derivations for concrete
   executions. [StageWitness](src/StageWitness.antt) proves that the
   original packed input represents M and derives the generator result
   from the universal theorem. Its recursion and reduction limits are
   local to the example.

## Boundary

The memory layout is one live, writable, unaliased 524,288-byte block
at address 65,536 with provenance for block 0. Successful traces use
in-range indices, u64 stores and a cursor that never receives the
overflow sentinel. There is no general termination or space bound.
The representation relation is independent of the sparse snapshot
reader and has no 128-level cutoff.

[Upstream correspondence](UPSTREAM.md) relates these traces to finite
replays of `RattleDenotation.run_function` and `enter` on the generated
table in both directions. It assumes granted frame reservations. Resource
bounds and the link from these replays to full machine outcomes remain
open. The host packer, C renderer and native toolchain also remain outside
the refinement.
