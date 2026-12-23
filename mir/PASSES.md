# Composing verified Rattle MIR passes

[PassPaths](src/PassPaths.antt) takes a Paths interpreter with opcode
dispatch all the way to a call-free rolling row. The same interface lets a
pass work directly on a linked Rattle program even when the Words importer
cannot represent it.

From the repository root, follow [setup](WORKFLOW.md#set-up), then run

```sh
make -C mir passes
```

This runs [the driver](mvp/passes.py) with a fresh AnTT cache. Both kernels
replay the library and dependencies with the project's native nat, char
and string extensions. The driver requires an axiom-free dependency report
for every selected declaration. See `out/passes/proofs.txt` for their types
and reports. Four negative tests must fail at the intended declarations.

## What crosses a pass boundary

* **Rattle MIR** defines execution. [Program](src/Program.antt) already
  supplies `Table = FunctionId → Option Function`, `install` and
  `Equivalent`. Keep the upstream program fixed. Install only the new
  function table, preserving declarations, statics, foreign functions and
  system calls. [PassChain](src/PassChain.antt) requires the same occupied
  and empty slots at every ID, with unchanged generics, parameter types
  and result type. Only body and local storage can vary. This signature
  check alone says nothing about behavior.
* **Words** gives structured instructions for the restricted arena
  programs. [MIRFront](src/MIRFront.antt) recovers them from MIR.
  [Ready](src/TenInputs.antt) includes exact recompilation. A DP pass
  needs a finite list with this evidence and equality to the actual table.
  An effect-preserving body pass can work without it.
* **Packed streams and memory** let executable producers inspect code
  and compare encodings. [DPInstall.identify](src/DPInstall.antt) uses
  both round trips to turn equality of encoded inputs into equality of
  MIR. Separately, a running client's initial and final **machine memory**
  figure in the execution theorem. Comparing two encodings does not
  establish that theorem.

## How to add a pass

The interface in [PassChain](src/PassChain.antt) separates the domain of
the **transformation** from any limits on **executions**.

```antt
abbrev pub Pass : Program → (Table → Type 0) → Law → Type 1
Pass p D R = (fs : Table) → D fs → Result p R fs
```

1. Choose the fixed program `p`, an input predicate `D` and a preservation
   law `R p fs gs`. For an unrestricted body rewrite, use
   [PassEffects.lift](src/PassEffects.antt) with signature and denotation
   proofs. It maps sparse slots in place.
2. Return `accept gs abi proof` or use `gate` to check a condition.
   A result exposes its table, signature proof and acceptance bit.
   Acceptance requires the law. Declining requires literal equality to
   the input. Acceptance can include a no-op. A missing input proof
   prevents application at type checking time.
3. Compose with `chain join first second bridge`. The bridge proves the
   second predicate on the exact accepted intermediate table. If either
   stage declines, the result is the **original** table. On success
   `join` derives the final law from the two proofs.
4. Use `result.sound` with acceptance evidence or `certified` with a
   proof for the identity case. Use `transfer` to carry an existing
   postcondition on the return value and final memory to the output.

| First law | Second law | Join | Conclusion |
|---|---|---|---|
| Effects | Effects | `effects` | Effects |
| Effects | Returns D | `before D` | Returns D |
| Returns D | Effects | `after D` | Returns D |
| Returns D | Returns D | `returning D` | Returns D |

**Effects** means equal entry effect trees for every invocation.
[PassEffects.outcomes](src/PassEffects.antt) derives both directions of
Rattle's `MayEnd` for each outcome and event trace. Dispatch simplification
and [abstract interpretation](src/AIProgram.antt) provide this law.
`restrict` uses [MIRReuse.returns](src/MIRReuse.antt) to transport
successful replays through recursive calls and memory operations.

**Returns D** means that for every admitted invocation and initial memory,
a successful replay with value `v` and final memory `z` exists on one side
iff it exists with the same `v,z` on the other. It alone does not establish
existence, identical traces, stack consumption, faults or divergence.
[PassDP](src/PassDP.antt) derives this relation from [DPLaw](src/DPLaw.antt)
using replay existence and uniqueness on both sides. A recurrence rewrite
can remove entire call frames. Its law applies in the arena program to
the selected source family. Grid calls require `x + y ≤ 40`. Array calls
require the exact input span, capacity and family-specific `Fits`.
The pass checks the requested family and the installer's authorization.

## One checked chain

[The client](src/PassPaths.antt) uses the following composition.

```antt
pipeline k = C.chain (C.before (D.calls k))
    (λ fs (_ : Source fs). E.simplify 3 D.arena fs tt) (D.optimize k)
    (λ fs e ok. (T.paths, T.paths-input, bridge fs e ok))
```

* `E.simplify` composes dispatch removal with abstract interpretation
  at fuel 3. The `dispatching`, `recursive` and `direct` checks show the
  interpreter switches disappear and the intermediate table is exactly
  the recursive [Paths MIR](ten/paths.mir). No claim of an additional
  speedup from abstract interpretation is needed.
* `accepted`, `installed` and `residual` identify the actual output with
  [the rolling row](src/DPGrid.antt) and prove admission and absence of
  calls. Asking for Delannoy on this same input proves `rollback`, even
  after the first stage succeeded.
* For **every** initial arena and natural `x,y` with `x + y ≤ 40`,
  `executes` supplies both successful replays. `original-unique` proves
  the interpreter's result is the number of enumerated right/down walks
  and final memory equals initial memory. `unique` transfers that
  postcondition to every successful optimized replay using `both`'s
  underlying law. The negative tests try to change the signature, prove
  the bound at (41,0), upgrade the law and override a refusal.

## How far does this reach into Rattle source?

The same command feeds [paths.rt](passes/paths.rt) to the pinned Rattle
**reference frontend**, with an empty core and a dependency-free client.
[Reference.antt.in](passes/Reference.antt.in) links the compiled program
and applies both effect passes directly. Its preservation proof quantifies
over the compiled record. The observations below are computed regression
checks. The two effect passes leave this recursive function unchanged.
Compare `out/passes/paths.mir` with `out/passes/paths.after.mir` and see
`out/passes/observed.txt` for the layout and admission checks.

| Observation | Reference frontend | Arena benchmark |
|---|---|---|
| Entry and recursive calls | ID 2 | ID 0 |
| Arguments | two u64 | raw pointer and two u64 |
| Local variables | 50 after simplification | 9 in recursive input |
| Arithmetic | strict | wrapping |
| Words recovery | declines | exact round trip |

The frontend emits storage scopes and pointer temporaries. Renumbering
the entry would leave the calling convention and arithmetic differences
unresolved. This reference probe has no verified route-count specification.

The [production source](sol/paths-source/paths.rt) adds a route-count
contract and a termination measure. At the pinned revision the verifier
quotes a two-argument function with 15 local variables and strict
arithmetic. The [adapter](sol/paths-adapter/README.md) checks its full
shape and proves agreement across the two calling conventions. The
[Paths pipeline](sol/paths-pipeline/README.md) then applies the checked
installer and compares the exported rolling row with the route count.
The result concerns successful entry calls under the original bound.
It leaves the crate's `main` unchanged and makes no native code claim.
