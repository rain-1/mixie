# Self-application through Rattle's MIR denotation

For the six generated [Mixie functions](mvp/mixie.word), both AnTT
kernels check a finite execution of Rattle's `enter` from the 24 initial
words of the [witness](src/StageWitness.antt). The result is a handle
to the compiler generator. The proof derives the handle and final bytes.

```text
slot 1 = 23           static input is M
main(arena, 23, 23)   program and dynamic input are M
       ↓
returned handle in final arena, cursor ≤ 65536
       ↓
represented tree = Stage.generator
```

The general result applies to other represented programs and inputs.
For every accepted finite replay of `main`, the result represents the
tree evaluator's answer. It covers both static specialization and the
residual mode selected by slot 1 being zero.

## Reproduce

On the [usual toolchain](README.md#reproduce), run from the project root

```sh
make -C mir tools
make -C mir refine-test
make -C mir verify
```

The first test builds with a fresh cache, rechecks with both kernels and
runs negative tests. The last command checks the whole MIR library and
its existing regression tests. `make -C mir bootstrap-test` includes the
universal theorems and omits the more expensive closed self-application.

For reference, the local cold `refine-test` run took 62 seconds and
the largest child process used about 709 MiB of resident memory on
Linux. Both kernels checked 11,357 items including dependencies. These
measurements cover the whole test run, including compilation and negative tests.

Inspect the generated proof in `out/bootstrap/replay/src/Lib.antt`.
This project receives the function table and imports the fixed initial
witness. It receives no result snapshot or host-generated execution trace.

| Declaration | What the kernels check |
| --- | --- |
| `run-hits`, `run-alloc`, `run-apply`, `run-evaluate`, `run-static`, `run-main` | Each upstream call exposes exactly the expected open effects, for arbitrary u64 arguments. |
| `linked` | All six proofs are for this linked table. |
| `matching`, `tested` | Function 3 returns the expected bit and leaves memory unchanged. Matching and mismatching forms and symbols are exercised. |
| `exhaustion`, `boundary` | The last slot works. The next two calls return 8, write the marker and fail the cursor check. |
| `sound` | An accepted replay of the evaluator returns the represented answer. |
| `projections-upstream` | Four accepted replays imply the three Futamura projections and the residual result. |
| `completed`, `actual`, `upstream` | The initial self-application succeeds, represents the generator and has an accepted replay of the linked Rattle denotation. |

## Why the correspondence holds

[StageAddress](src/StageAddress.antt) separates the location of the
arena from the proof rules. [StageLink](src/StageLink.antt) and
[StageRules](src/StageRules.antt) instantiate them at the original fixed
address. The [native evaluator](PACKED_NATIVE.md) instantiates the same
rules with the address supplied by the Linux loader.

1. **Check the entry and every statement.**
   [StageRulesAt](src/StageRulesAt.antt) handles the signature, lookup,
   layout, frame, parameter and local checks, continuation after a
   branch, calls and returns. [StageScalar](src/StageScalar.antt) proves
   the integer equations for wrapping arithmetic, masks and comparisons.
   Constant shifts reduce in upstream integer semantics. The load and
   store rules check pointer arithmetic and the layout's byte codec.
   [The generator](mvp/correspondence.py) supplies proof terms. Each
   term must type-check against the linked MIR and the independent
   [effect equation](src/StageCode.antt).
2. **Leave replies open.** [StageLinkAt](src/StageLinkAt.antt) relates each
   effect to an equality of actual Rattle trees. A load continues for
   every matching byte response and a call continues for every u64
   return. The call node gives the exact invocation. No recursive call
   is replaced by an assumed value. There is no rule for unsupported
   syntax or an unexpected event.
3. **Construct executions.** [StageLift](src/StageLift.antt) recurses on
   a successful fragment trace. It supplies actual memory answers and
   recursively constructs a replay of the callee before resuming the
   caller. [StageUpstream](src/StageUpstream.antt) proves that a valid
   cursor stays valid along successful traces. Applying this construction
   to the initial witness gives the concrete upstream result.
4. **Recover executions.** [StageObserve](src/StageObserve.antt)
   exposes the root of each tree from finite [Replay](src/Replay.antt)
   evidence. Its recursion budget is derived from that evidence.
   [StageRecover](src/StageRecover.antt) then recovers the returned
   word, final block, memory relation and, on acceptance, a fragment
   trace. This works with arbitrary return values and final memories
   as inputs to the theorem. [Packed refinement](REFINEMENT.md) gives
   the returned tree its meaning.
5. **Thread the arena.** [StageSeries](src/StageSeries.antt) applies
   recovery four times with one checked mode store after the first
   call. The intermediate handles have no assumed meanings. The
   original witness establishes the first call. The separate
   [DUP and ID demonstration](PROJECTIONS.md) establishes all four
   calls for two sources and three inputs each.

## Failure and scope

The initial memory is one aligned, writable block of 524,288 bytes at
address 65,536 with block 0 provenance and an immutable operand pool.
Recovery requires the word representation and a cursor above slot 8.
The tree theorem also requires valid program, input, mode and base roots.

Checking the final cursor matters because 8 is a legitimate handle.
[StageGuard](src/StageGuard.antt) proves the marker 65537 persists
through stores and nested calls, and that an accepted final cursor
implies every earlier cursor write was safe. [StageCases](src/StageCases.antt)
proves the exact overflow effect and rejection from the final bytes.

The reverse theorem covers finite normal returns under the replay
relation with plain memory operations and granted frame reservations.
In the forward direction, [StageLift.limited](src/StageLift.antt)
preserves depth. [SoloSteps.run](src/SoloSteps.antt) constructs an actual
single-threaded machine path on a supplied arena. The [packed
demos](SELF_ANALYSIS.md) also exhibit a path to stack overflow if the
first reservation is denied. General termination, initial placement
and sufficient native resource bounds remain open.
The separate [Words preservation theorem](WORDS.md) relates machine
outcomes of source and residual MIR. Host serialization and native code
generation remain outside this result.

The negative tests regenerate proofs for a changed label constant,
inverted equality tests, an incorrect cursor marker and a redirected
recursive call. They require rejection in the corresponding function
proof. A missing local also fails, even though its body still satisfies
the earlier symbolic equation.
