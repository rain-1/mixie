# Proofs for production Rattle routines

Use the [pinned toolchain](../../../WORKFLOW.md) and its sibling Rattle
checkout. From the repository root, run

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir -p out/expanded/temp
export TMPDIR="$PWD/out/expanded/temp"
make -C mir source-refinement
```

This runs the [specialization laws](../checked5/README.md), rebuilds the
production artifacts via their prerequisites and runs [prove.py](prove.py).
To repeat just the source proofs after that build, run
`python3 -B mir/sol/bootstrap/producer6/prove.py`. The script prints its
work directory under `out/sw6` and keeps the kernel reports there.

## What the proof checks

* [select](../emitter/rewrite.rt) chooses the zero arm exactly when the
  selector is zero, allowing either arm to have the same destination.
  A negative control reverses the test and requires a failed return goal.
* In the same production file, a result of 1 or 7 from `classify` requires
  a live instruction, the corresponding opcode and a known fact. A zero
  result on a live instruction with a known fact excludes both opcodes.
  The contract does not constrain other nonzero result codes.
* The harness extracts [merge](../bta/analysis.rt), exposes it as a total
  function and adds a contract. There are at most 65,536 registers.
  For both row indices the last offset
  `(1 + 2 * regs) * index + 2 * regs` must be below the slice length.
  The [loop invariant](proofs/Invariants.antt) bounds the register index
  and decreases the number remaining. The theorem covers arithmetic,
  indexing, termination and preservation of slice length. It leaves the
  meaning of the stored facts and the change flag open.

The harness runs Rattle contracts, theorem generation and typing. Both
AnTT kernels check six named declarations for the emitter and four for
merge. Each audited declaration has no axiom dependencies. These checks
use the pinned core contracts and native extensions. The host compares
the standalone MIR bodies with the production modules, ignoring byte
offsets. It checks the same bodies and their callers in the packaged
specializer and checks for direct calls to each routine.

## Remaining source-level proof work

The [subsequent proof](../producer7/README.md) treats partial correctness
at the lowered machine level. The following diagnostic tracks a separate
goal of discharging the Rattle crate's own obligations.

To inspect the complete unannotated analyzer, set WORK to the printed
directory and run

```sh
python3 -B mir/sol/bootstrap/producer6/prove.py --trial-analysis "$WORK"
```

This diagnostic propagates Rattle's nonzero exit status. The initial run
reported 24 goals for merge, 71 for analyze and 55 for bta_contexts. It
runs without the isolated merge contract. Those counts describe this
trial only. They do not measure all remaining semantic proof work.

The caller must establish the row bounds from validated images and
maintain the worklist and scratch layout. A proof that every propagated
constant agrees with execution is needed before the decision contracts
justify all emitted rewrites. The template, graph optimizer and emitter
loops also need their own correctness proofs. The host comparisons,
front-end lowering and native execution remain outside these theorems.
The complete executable still uses the unproved build path.
