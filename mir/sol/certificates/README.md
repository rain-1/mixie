# Checked suffix recurrence certificates

[Install.optimize](src/Install.antt) installs a rolling scan for a single
recursive MIR function after checking a suffix recurrence certificate.
The caller supplies the scoring specification and the corresponding
arithmetic proof. Discovery runs on the input table and is independent
of both. The installer uses the supplied specification and the
proposed witness for each source.

1. [Propose.propose](src/Propose.antt) recovers the input's Words code and
   runs `Mixer.DP.analyze`, the public entry point that executes
   `DP.choose (DP.collect code DP.initial)`. A successful proposal carries
   the recovery equation and the suffix-plan equation. The raw affine
   fact list is internal to Mixer. Its suffix plan requires the ordered
   edges `(+1, -1)` and `(+2, -2)`.
2. [Shape.parse](src/Shape.antt) checks the original Rattle MIR. It checks
   the function signature and frame, both base-case tests, each access
   through the arena pointer and 16-bit index mask, the two self-call
   destinations and uses, and the argument arithmetic. The parser
   extracts the empty seed, physical registers and two scalar trees
   and proves that reconstructing them gives the entire input table.
   The layout check requires eight distinct word locals. Purity checks
   both scalar trees, including dead branches.
3. [Recursive.checked](src/Recursive.antt) proves execution of that
   reconstructed source for any arena containing the input slice.
   Its induction supplies the child executions at `(i + 1, n - 1)`
   and `(i + 2, n - 2)`. The frame lemmas justify every
   operand read after register updates, including the two call results.
   The scalar obligations refer to the exact source trees and physical
   registers. Every successful replay has the specified result and
   final arena.
4. The proposal maps the four scalar inputs to the scan's register
   convention, then emits MIR through `DPArray.emit`.
   [Install.exact-proposal](src/Install.antt) checks the seed and both
   normalized bodies against the RIV-34 rule and proves equality of the
   complete emitted table with that rule's scan. The rule's `Computes`
   evidence checks the arithmetic, result and live registers in
   the captured trees. The certificate also requires frontend admission
   and call freedom for the scan. [Install.verify](src/Install.antt)
   applies RIV-34's rolling theorem to the exact emitted table.
5. [Install.returning](src/Install.antt) transports a successful replay
   in either direction under the original slice and arithmetic premises.
   Declining at discovery or omitting the arithmetic certificate returns
   the entire original list. [Install.fallback-same](src/Install.antt)
   gives agreement on all machine outcomes and event traces on that
   branch, including invocations outside the suffix domain.

[Challenges.contract](src/Challenges.antt) preserves all nine original
array contracts with their existing `TenSpec.Fits` premises and
`TenSpec.solve` results. Each chosen table installs exactly the existing
`DP.propose` output. [Renamed](src/Renamed.antt) permutes the head and
second-item registers, both call destinations and all four coordinate
temporaries of Nonadjacent. It retains the same public contract and
installs the same scan. [Novel](src/Novel.antt) independently specifies
seed 7, singleton `2*x + 1` and step `(a+x) + (b+y)`. Its sample
`[3, 4, 5]` returns 45. The module proves that the singleton multiplication
and final score addition overflow examples fail `Fits`.

## Reproduce

From the repository root with the prebuilt Rattle tools described in
[the MIR workflow](../../WORKFLOW.md), run

```sh
git rev-parse HEAD
git -C ../rattle rev-parse HEAD
git -C ../rattle status --porcelain
make -C mir doctor
python3 -B mir/sol/certificates/check.py
make -C mir ten-dp
```

The standalone driver creates a fresh elaboration cache and runs
`antt-core --kernel both --allow-native-ext nat,char,string -j 3`.
It saves the axiom dependency reports in
`out/sol/certificates/run-*/proofs.txt`. A separate cache isolates the
deliberately rejected declarations. The driver also quotes both source
and installed tables for the renamed and novel examples, runs each
through the MIR tree interpreter and the GCC backend, and compares
against independent Python oracles. It checks three slice placements
including the last word of the arena, exercises maximum-word results,
and compares all native arena bytes before and after each invocation.

[Mutations](src/Mutations.antt) checks proposal rejection for altered
child offset, child length, foreign callee, aliased call destinations,
both base guards, the address-mask destination, the declared frame,
and writes in live and dead arms. Five of those still propose the suffix
schedule. A changed seed and a changed score still form valid recurrence
shapes, but the original specification cannot certify them. The mutation
module exercises table-identity fallback for those two inputs and the
wrong child offset. The scratch project requires separate type errors
for attaching the old seed, source arithmetic or target arithmetic
proofs, changing the emitted scan seed, and treating the rolling answer as
a scratch register.

## Results

| Command | Result |
| --- | --- |
| `make -C mir doctor` | Confirmed the pinned Rattle revision, both AnTT tools, all mounts, the 11 fixtures and the Chez Paths(2,3) result of 10. |
| `python3 -B mir/sol/certificates/check.py` | Fresh elaboration admitted 144 local declarations with zero holes. The new and proved kernels replayed 13,226 items. All 41 selected dependency reports showed `axioms: none`. Ten structural mutants and five deliberately invalid proof attachments were rejected. |
| `make -C mir ten-dp` | Both kernels checked 100 axiom-free conclusions. All 14,292 native comparisons and 84 additional stress cases passed across the nine arrays and two grids. Both existing mutation tests rejected their altered declaration. |

The standalone execution run checked 8,202 input-and-offset pairs
through both MIR tables in both engines. On the shared nine-element
workload, recursive calls fell from 108 to zero for each example.
Interpreted statements fell from 1,273 to 151 for renamed Nonadjacent
and from 1,341 to 153 for the new score.

## Scope

The proof base is Mixie `5650478cbaae129857971c679f90dbe8287a82f6`
and Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`. The two kernels
use the pinned native nat, char and string extensions. The executable
comparisons exercise the reference MIR interpreter and GCC separately
from the Rattle theorem.

This is a standalone pass for the RIV-34 two-suffix recurrence, an
11-word scratch frame with the Words ABI, the fixed test and address
scratch locals, and distinct in-range dataflow registers. The proposal
uses the admitted Words fragment. Other control-flow shapes, register
reuse within the prologue, grids and general-purpose inference of
arithmetic proofs are outside this certificate's scope. The shared
installer remains the entry point for the grid passes. Accepted-run
agreement holds under `i + length xs ≤ 65536`, `Span`, and the scoring
rule's `Fits`. The theorem concerns bounded Rattle executions and their
successful replays. The runtime comparisons are empirical coverage of
the MIR exporter and the native backend.
