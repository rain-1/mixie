# Successful specialization of the linked Rattle producer

[The proof](PROOF.md) is for the lowered implementation of
[project.rt](../futamura/project.rt) linked to the template, optimizer,
analyzer and emitter. It covers the word-only B1 domain of the projection
driver, including backward jumps, and specialization of this producer on
itself and on an interpreter. It is a partial correctness result. A
short buffer, exhausted fuel or a trap gives no successful artifact.

For every valid interpreter I and vector P of static words, let T be the
target of a successful run. Then for every dynamic input, arena, pair of
spans and execution budget,

```text
checked(T, P, inputs, xs, mem, rd, len, wr, cap, f)
  = checked(I, P, inputs, xs, mem, rd, len, wr, cap, f)
```

The packet embeds P. Its caller supplies no further static arguments.
The proof also derives the same packet for direct compilation and both
generated paths when they succeed. No premise requires an output validator,
a successful certificate search, or an equality test between executions.

## How to audit the result

This is a **mixed proof**. The parts have different trust boundaries.

| Evidence | What it establishes |
| --- | --- |
| [Symbolic execution](symbolic.py) and [conditions](check.py) | Z3 checks local transitions of the actual linked MIR at fixed loop heads for symbolic words, arrays and indices. The 191 feasible path segments include both sides of data-dependent decisions. |
| [Simulation](Simulation.antt) and [audit](kernel.py) | Both AnTT kernels check ten named declarations with no axiom dependencies. They derive stability over a finite trace and equality of the direct execution and public observations from local hypotheses. |
| [Composition argument](PROOF.md) | The mapping of machine registers and heap slices to AnTT predicates, loop induction, call effects and the discharge of the theorem hypotheses are mathematical arguments reviewed by hand. |
| [Build and correspondence](correspondence.py) | Reconstructs the exact graph from production MIR, verifies recorded source, compiler, graph and driver hashes, and compares native, lowered and generated execution on additional examples. |
| [Mutation tests](mutations.py) | After admission, nine individual machine instructions are skipped in turn. Each requires a satisfiable solver counterexample. |

The full connection from MIR execution to the AnTT premises is **not
kernel-checked**. The symbolic executor, the Z3 results, the manual parts
of the proof and the semantics of the core library operations are trusted.
The AnTT audit uses the native natural-number extension. The proof starts
at the lowered machine. Source lowering and native code generation have
separate correspondence evidence, with no universal compiler-correctness
claim. The native driver still uses `--unproved`.

## Replay

From the repository root with the [pinned Rattle toolchain](../../../WORKFLOW.md)
and sibling checkout, run

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir -p out/expanded/temp
export TMPDIR="$PWD/out/expanded/temp"
python3 -m pip install --target out/sw7/deps -r mir/sol/bootstrap/producer7/requirements.txt
make -C mir source-producer
```

The target rebuilds and checks the previous projection suite before this
proof. For a fast recheck against that build, run

```sh
d=mir/sol/bootstrap/producer7
python3 -B "$d/correspondence.py"
PYTHONPATH=out/sw7/deps python3 -B "$d/check.py"
PYTHONPATH=out/sw7/deps python3 -B "$d/mutations.py"
python3 -B "$d/kernel.py"
```

A different producer hash requires review of the instruction indices and
the argument below. The older [standalone Rattle contracts](../producer6/README.md)
remain independently replayable. This proof does not discharge the raw
crate's separate safety and totality diagnostics.
