# A self-applicable generator for Words

The default [Words build](mvp/compile.py) now gets its MIR by running a
generated compiler. This also applies to the [dynamic programming
build](dp/bench.py). AnTT proves equality with the existing whole-program
MIR pass for any supported function table, with no bound on syntax size,
loop iterations or call depth. The specializer runs in a first-order tree
language. Rattle MIR is the target of the generated compiler. The [MIR bootstrap](BOOTSTRAP.md)
also runs this tree evaluator in MIR and uses its generated compiler
to rebuild the evaluator itself.

The [unified path](UNIFIED.md) now uses a self-optimized shape pass
inside compilation and proves identical residual programs. It drives
the [native proof example](NATIVE.md).

## Try it

Follow the [toolchain setup](README.md#reproduce). On x86-64 Linux, from
the Mixie root, run

```sh
make -C mir tools
make -C mir stage-test
make -C mir words-saved SOURCE=mvp/examples/fibonacci.word
out/mvp/fibonacci/compiled 10 0
```

The answer is 55. The [bootstrap test](mvp/stage.py) writes two reusable
trees, `out/stage/generator.tree` and `out/stage/compiler.tree`. Their
constructor syntax and proofs are in `out/stage/src/Lib.antt`.
The loader accepts a restricted set of constructors and numerals. AnTT
checks the elaborated trees. The test rechecks both kernels in a fresh
cache, uses the saved compiler on a recursive program and an array sum,
then corrupts each image separately and requires a type error.

In the saved path only the stored compiler runs to produce the bodies.
Checking its origin still requires the definition of the generator.
An image is executable tree data for the AnTT evaluator, not an ELF file.

## What runs

[Stage.antt](src/Stage.antt) adapts the [tree calculus](../verified/src/Core.antt)
to Rattle operand data and MIR instruction templates. The closed program
`M` consists of tests, child walks, recursive calls, quotation and ordinary
tree constructors. There is no instruction that invokes specialization.
The evaluator recurses on finite input trees. Recursive calls *in the
compiled Words program* are retained as calls, so compilation never needs
their dynamic results.

The executable path is

```text
boot       = interpret M M M
generated  = run boot interpreter
builders   = run generated (encode code)
body       = decode builders
```

The interpreter here is the static opcode dictionary. The original
dynamic semantics is given by the full Words MIR interpreter, including
its switches. The two are related by a separate proof.

| Theorem in Stage | Statement |
| --- | --- |
| `first` | Executing a residual agrees with ordinary interpretation for all programs and both inputs. |
| `representation` | Ordinary interpretation of M implements the structural specializer. |
| `second` | Running a compiler obtained by specializing M gives the same residual syntax as direct specialization. |
| `third` | Specializing M on M produces a generator which generates exactly that compiler for every interpreter. |
| `bootstrap`, `fixed` | Ordinary interpretation of M on itself produces that generator. Feeding M to the generator reproduces it. |
| `builds`, `executes` | Running the bootstrapped stages gives the same syntax and behavior as the direct route. |

These statements hold for all trees. Products of Boolean truth tables
are unnecessary. A printed tree can still be large because quotation
retains entire subtrees and the printer expands shared structure.

## From trees to Rattle semantics

[StageWords.encode](src/StageWords.antt) records literal instruction
numbers, operands, destinations, callee IDs and control structure.
It never inserts handler bodies. The dictionary maps instruction numbers
to specific operations such as wrapping addition. Four structural labels
encode loop exits, conditional branches, the two arms and loops.
[The alternate dictionary](src/StageTests.antt) changes addition into
multiplication on the same input without changing the generator or
decoder. Both resulting MIR bodies are checked by reduction.

The [interpreter and decoder](src/Words.antt) share the definition of a
handler. The interpreter constructs a 16-arm dispatch. The decoder
receives a chosen recipe, emits that instruction sequence and joins
the continuation. `StageWords.instruction` checks each case for arbitrary
operands and continuations. `agreement` then recurses on the program
under arbitrary incoming Boolean facts, tracking the extra knowledge of
the condition inside each arm and the reset at loops. `exact` composes
this argument with self-application.

[StageProgram.correct](src/StageProgram.antt) lifts the equality to
the entire table. For every invocation, outcome and event sequence,
the input MIR can finish with those observations exactly when the
generated MIR can. The underlying [machine simulation](src/Simulation.antt)
handles memory, effects and recursion. The precondition checks literal
opcode numbers 0 through 15 throughout the syntax. This is a preservation
theorem, so it also covers programs that can fault. It makes no claim
that arbitrary inputs are well typed or terminate.

[SummaryWords.generated-correct](src/SummaryWords.antt) additionally proves
that every plan lowered by the summary compiler meets the opcode condition.
The theorem compares that plan's interpreter MIR to its generated MIR.
For each build, the backend re-encodes the function list it parsed.
The certificate checks `exact` against the generated list, `direct`
against the previous pass, `eliminated` for absence of switches and
`correct` for full outcome preservation.

## Scope and next obligations

* Self-application is proved for the structural staging language. The
  separate [Boolean experiment](README.md#how-self-application-works)
  executes its specializer as MIR. The [packed evaluator](BOOTSTRAP.md)
  executes the structural specializer with a finite arena. Its returned
  images have per-run proofs. The [refinement theorem](REFINEMENT.md)
  covers all successful finite executions of the direct MIR fragment,
  including Rattle's byte-level memory operations. The correspondence
  to full upstream instruction and call semantics remains open.
* The Scheme reader, equation normalization and the proof relating the
  DP scan to its initial Words loop remain separate obligations.
* The Words reader, C renderer, GCC, linker and process startup are
  outside the MIR theorem. The [checked x86 block backend](../verified/README.md)
  covers a smaller instruction grammar. It does not certify Words binaries.

Run `make -C mir words-bench`, `make dp-test` and `make -C mir verify`
for the native suites, negative tests and earlier projection regressions.
