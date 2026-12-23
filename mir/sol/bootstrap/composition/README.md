# Composing the second and third Futamura projections

With the bootstrap toolchain on `PATH`, run
`python3 mir/sol/bootstrap/composition/check.py` from the repository root.
It checks five declarations in the stock `proved` and `new` AnTT kernels
and requires an empty axiom audit for each. It also checks a standalone
proof and requires both kernels to reject substitutions of the wrong
stage's readiness witness, the interpreter's budget for the target's
budget, and a fixed failure and memory for the claimed observation.

The [AnTT module](src/Lib.antt) quantifies over a code type, a deterministic
runner, a specializer, and a per-request resource readiness relation.
`with-static x request` supplies the static argument `x` before the dynamic
request. The specializer consumes two code arguments through
`with-static program (compile binding)`. An interpreter receives a source
program and runtime input through `with-static source (execute input)`.

- The second projection specializes the specializer to an interpreter,
  yielding a compiler. The compiler returns the same target artifact as
  directly specializing the interpreter to the source program.
- The third projection specializes the specializer to itself, yielding a
  generator. Applying the generator to an interpreter returns the same
  compiler as the second projection. Running that generated compiler on
  a source program preserves the source interpreter's observation.
- The two-interpreter theorem uses one successful generator construction
  and independent direct-specialization and readiness evidence for two
  distinct interpreter codes. It derives both compiler results at their
  respective budgets.

A run returns either an artifact or an observation. A successful runtime
observation includes the return value, output count, and final memory.
A failure includes its status and final memory. The projection equations
preserve the complete observation, so they also preserve the value at
each address, including on failure. The runtime input carries its initial
arena and read and write slices. The three fields of `Limits` represent
fuel, output capacity, and workspace capacity. The runner and readiness
relation supply their meaning, including when a budget permits preserving
an interpreter's observable failure. Each production stage and execution
can use a different budget.

The theorems take the one-step specialization law as an explicit
argument. For a successful artifact-producing specialization, that law
requires readiness for the original and residual executions, then gives
equality of their results. Each theorem spells out the successful stages
and the readiness witnesses it needs. It derives the result of applying
the compiler or generator from direct specialization, and relates a
separately reported successful artifact to that derived result when
proving behavior. A failed stage cannot supply the successful-stage
equality the theorem requires.

The kernel audit covers these deductions. An instantiation for the
production optimizer must provide a runner for its code and requests,
prove that runner's one-step law under a justified readiness relation,
and supply witnesses for the actual stages. The fixed client certificate,
analysis facts, and native replay checks in this bootstrap tree provide
separate evidence. This module has no bridge that instantiates its law
from them or identifies production bytes with values in its code type.
