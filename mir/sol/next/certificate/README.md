# Portable optimizer certificate

Export from the Mixie root after preparing `out/analyzer-native` and the
Rattle backend mounts using the [native build](../../../STACK.md). Export
requires Python 3.10+, Git, and the sibling pinned Rattle checkout. It
copies the generated native optimizer ELF, the generated Build proofs,
and the AnTT sources of the mounted projects needed for replay. Mounts are
rewritten to relative paths. The executable is stored as data.

```sh
work=$(mktemp -d)
python3 -B mir/sol/next/certificate/check.py export "$work/certificate"
python3 -B mir/sol/next/certificate/check.py verify "$work/certificate"
python3 -B mir/sol/next/certificate/check.py tamper-test "$work/certificate"
```

The tamper test flips one bit of the ELF in a temporary copy and requires
the verifier to report an ELF mismatch. Verification checks the exact file
inventory, byte counts and SHA-256 digests using only Python. The directory
can be moved to another machine. Use a trusted copy of `check.py` and pass
`--manifest-sha256 DIGEST` with the manifest digest from a trusted channel
to bind verification to a particular export. A manifest supplied with the
bundle establishes internal consistency.

## Independent proof replay

On the replay machine, put independently obtained `antt` and `antt-core`
from the [pinned Rattle checkout](../../../README.md#reproduce) on `PATH`.
Replay uses the supplied source and a fresh temporary cache. It needs no
Mixie checkout, Rattle mounts, compiler invocation or optimizer execution.
Allow several minutes and several GB of RAM for cold elaboration and
kernel checks.

```sh
python3 -B /path/to/trusted/check.py replay /path/to/certificate
```

Replay verifies the manifest, checks `projects/Build/src` and
`projects/LoadedOptimizer/src` using AnTT, and passes the resulting
objects to `antt-core --kernel both`. It requires an empty transitive
axiom list for these declarations.

| Declaration | Conclusion |
| --- | --- |
| `Build.Checked.executable` | Rattle compilation relates the backend program to the checked file. |
| `Build.Analyzer.mir-correct` | The analyzer's MIR transformation preserves the proved semantics. |
| `Build.Analyzer.fixed` | The self-optimized analyzer is a fixed point at its certified budget. |
| `Build.Client.correct-layout` | The client transformation preserves semantics at its original layout. |
| `LoadedOptimizer.Final.execution` | Execution from loaded memory reaches the certified readback. |
| `LoadedOptimizer.Final.ready` | The loaded execution discharges the wrapper safety premise. |
| `LoadedOptimizer.Final.runs_as` | The exact certified file refines the source under the stated launch conditions. |
| `LoadedOptimizer.Final.normal_exit` | Every reachable ordinary exit under those conditions has status zero. |

Replay also normalizes the `image` definition in `Build.Checked` and
compares every byte to the bundled ELF. Read the theorem types in the
bundled sources to inspect the precise hypotheses and conclusions.

## Trust assumptions

The manifest digest needs trusted provenance to identify a specific
publication. Replay trusts the AnTT kernel implementations, their
`nat`, `char` and `string` extensions, and the normalization and byte
comparison used to bind the ELF to the term. The kernels permit two
classical axioms for unrelated library declarations and require zero
axioms in the listed theorem closures.

The executable theorem is relative to Rattle's x86 and Linux semantics,
including its valid launch, host and initial process premises.
Applying it to physical execution requires those models and premises to
match the real platform. The normal-exit theorem leaves room for stack
reservation failure and makes no termination claim.
