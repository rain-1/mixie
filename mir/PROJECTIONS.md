# All three Futamura projections from packed memory

Mixie specializes itself to make a compiler generator. Give that generator
a tiny interpreter and it produces a compiler. Give the compiler two
source programs and it produces two different programs that run on data.
Both Rattle kernels check the whole example, including the six outputs.

## Run it

On the [usual Rattle toolchain](README.md#reproduce), run from the project root

```sh
make -C mir tools
make -C mir projections-test
```

The test writes the certificate to `out/projections/src/Lib.antt` and the
readable observations to `out/projections/report.txt`. A fresh run gives

```text
Mixie(Mixie, Mixie)  → generator @588
generator(language)  → compiler @713

compiler(DUP) → @739   x ↦ pair(x, x)
  arg                     → pair(arg, arg)  @742
  quote(arg)              → pair(quote(arg), quote(arg))  @742
  pair(arg, quote(arg))   → pair(pair(arg, quote(arg)), pair(arg, quote(arg)))  @744

compiler(ID) → @8   x ↦ x
  arg                     → arg  @8
  quote(arg)              → quote(arg)  @28
  pair(arg, quote(arg))   → pair(arg, quote(arg))  @29
```

An `@` number is a word index in that execution's arena. Both of the
first two DUP results occupy slot 742. They start at the same allocation
cursor in independent runs. In the first final block the children are
8 and 8. In the second they are 28 and 28. The proof identifies each
result by its handle **and its final memory**.

## The language

The [interpreter](src/StageFixture.antt) checks the source label. Label
0 selects duplication and label 1 selects identity. In the tree calculus
the three inputs to compiler generation and compilation are

```text
language = branch (symbol 0) (later pair arg arg) arg
DUP      = later (label 0) arg arg
ID       = later (label 1) arg arg
```

In executable syntax `arg` refers to the current input. Trees can also be
passed as data, so `arg` itself is the simplest concrete input. The boxed
input tests an opaque quote. The nested pair exercises recursive descent.
The compiled programs contain no source-label test.

## What the proof derives

[StageFixture](src/StageFixture.antt) extends the original packed M witness.
The arena starts with 30 words including the header. The proof preserves
all old live nodes and checks the new roots.

| Initial word | Role |
| --- | --- |
| 0, 1 | Next free slot 30 and static root 23 |
| 8 | Shared `arg` node and first input |
| 23 | Mixie M |
| 24, 25 | Duplication arm and interpreter |
| 26, 27 | DUP and ID source trees |
| 28, 29 | Boxed input and nested input |

[StageDemo](src/StageDemo.antt) threads the returned state through ten
invocations of the same six-function MIR evaluator. The conventional
projection numbers run in reverse order when bootstrapping.

| Projection | Concrete operation | Meaning of the returned tree |
| --- | --- | --- |
| Third | Run M with static M and dynamic M | Compiler generator |
| Second | Run that generator on the interpreter | Compiler for the two instructions |
| First | Run that compiler separately on DUP and ID | Specialized programs |
| Execution | Run each program on three inputs | Same result as interpreting its source |

After self-application the proof checks one store of zero to slot 1,
switching to residual execution. Both compilations start at the resulting
compiler's final state. Each trio of executions starts at its own
compiler call's final state. The proof requires no inserted generator,
compiler, returned handle, intermediate snapshot or execution trace.

[StageRun](src/StageRun.antt) keeps a word view of the bytes to make
kernel reduction feasible. Each store proves the updated views agree.
Each load uses the byte-level read theorem. A successful search constructs
a [StageTrace](src/StageTrace.antt) derivation. The [upstream proof](UPSTREAM.md)
turns it into a replay of Rattle's linked `enter` with an accepted final
cursor. [StageSeries](src/StageSeries.antt) recovers the meanings of all
four stages along each path.

The generated `completed` proof checks success by reduction.
`demonstration` establishes all ten upstream replays, the mode store,
the generator, the compiler, both residual trees and all six outputs.
`quoted-result` singles out DUP on the boxed input. The test requires
AnTT to reject changes to the interpreter's packed key, the claim that
DUP is identity, and the substitution of the first DUP output for the
second. The Python driver formats observations from the final bytes
after both kernels have checked the proof.

## Scope

The generated programs are executable trees run by the linked MIR
evaluator. [StageRun](src/StageRun.antt) now supplies a bounded Rattle
machine path for each of the ten invocations, including a final halt,
and a separate abort path if the first frame is denied. Each starts
a single thread on the indicated writable arena. The search uses fuel
256 and call depth 48, giving at most 49 caller entries including the
initial return continuation. See [the machine proof](SELF_ANALYSIS.md)
for the remaining driver, placement and native compilation boundaries.
