# A self-applicable specializer in AnTT

[Mix](src/Mix.antt) is an executable tree in the language that it
specializes. Specializing it with respect to its own syntax produces a
[compiler generator](results/Generator.antt). Give the generator an
interpreter and it produces a compiler. Give it Mix again and it produces
the same generator. Both AnTT kernels check equality of the actual trees.

## Run it

Use the [pinned Rattle toolchain](../../../../WORKFLOW.md) with this
Mixie revision, Python 3.11+ and the two AnTT executables built by
`make -C mir tools`. Run from the Mixie root.

```sh
make -C mir demo-antt-selfmix
make -C mir verify-antt-selfmix
make -C mir test-antt-selfmix
```

The demo uses just [Machine](src/Machine.antt), the saved generator and
[Example](Example.antt) in a fresh project. The first example compiles
`a * x + b` for arbitrary static coefficients and proves the result for
all runtime inputs. The second keeps the loop and the conditional when
the iteration count is dynamic. It checks the generated syntax for every
increment and evaluates six increments of seven.

Verification bootstraps from source. It prints a directory containing each
stage, its own cache, the exported trees and the kernel reports. Tests
also repeat the build starting with the saved generator and check that
altering the generator, a compiler or the printed arithmetic breaks the
corresponding proof. Both runs compare the exported files byte for byte
with [results](results/receipt.json).

## Where the specialization happens

The [machine](src/Machine.antt) has two inputs, `st` and `dyn`. A program
marks which operations to execute at specialization time and which to
emit for runtime. For example, `app` evaluates a primitive, `emit` builds
a runtime call and `up` quotes a known value. A static `walk` revisits
the program with a different static input. A dynamic `loop` changes the
runtime input and keeps the original static argument.

Mix pattern matches on these encodings using the same operations.
There is no primitive for specializing a program. `specialize p s` runs
Mix with program syntax `p` and the value `s` known to that program.
`run` executes a generated unary program. The [core proofs](src/Lib.antt)
and [export proofs](results/Laws.antt) relate the stages.

| Stage | Computation | Project inputs besides Machine |
| --- | --- | --- |
| Bootstrap | `G = specialize mix mix` | Mix |
| Generate compilers | `C = run G interpreter` | G, Clients |
| Specialize | `R = run C static` | Compilers, static arguments |
| Check | `run G mix ≡ G`, `C ≡ specialize mix interpreter`, `R ≡ specialize interpreter static` | All originals and exported trees |

The generator is built before either [client](src/Clients.antt) is in
scope. The [driver](driver.py) invokes AnTT normalization and copies
the resulting constructor data between isolated projects. The compiler
stage has no dependency on Mix. The residual stage has no dependency on
Mix, its generator or the original interpreters. Original inputs return
in a separate proof project to check the results.

## What ran in the proof workload

The existing recognizers extract the cursor increment from Take and
bounded little-endian reads from Offsets. The generated compilers supply
one eight-step cursor expression and four eight-byte expressions at
offsets 0, 8, 16 and 24. The [printer](images.py) maps the residual
operations to AnTT syntax. The existing emitters build the surrounding
functions and proofs. This path bypasses the generated-source cache and
starts with an empty object store.

For each of those five static requests, the kernels check that running
the residual tree on **any** runtime tree gives the original interpreter
result. They also check the printed arithmetic with the cursor, bytes and
tail left as variables. Separating tree equality from execution keeps
the individual proofs inside the default kernel step budget.

The joint check independently compares the generated Take and Offsets
source, object graph and proof statements with the [reviewed
graph](../scale/pins.json). It covers 180 modules, 11,635 items, 24
public claims and six generated laws. The separate self-application
project checks 34 named claims and the standalone demo adds five.
Both kernels run with native natural numbers enabled. The audit requires
the named results to have no axioms.

## Scope

This is an offline specializer for an explicitly staged tree language
embedded in AnTT. The recursive evaluator has a depth bound of 4,096.
The syntax is untyped and the author supplies the staging annotations.
The proofs cover self-generation, the named compiler instances and
their stated input families. A general correctness theorem for arbitrary
well-staged programs remains open. The Python recognizers, module
emitters and Rust proof checker remain external. This experiment makes
no performance claim and leaves the default verifier unchanged.
