# Self-application control simulation

From the Mixie root, use the frozen run directory produced by the Futamura
bootstrap. Use the most recent sealed run.

```sh
mkdir -p out/expanded/temp
PATH="$PWD/../rattle/antt/target/release:$PATH" \
TMPDIR="$PWD/out/expanded/temp" \
python3 -B mir/sol/bootstrap/graphlaw5/check.py "out/sw4/$(cat out/sw4/latest.txt)"
```

The checker reads the generator and both compiler paths for the accumulator and
stack interpreters. It verifies the freeze store, checks the exact closure
binding and independently projects the linked entry's machine instructions into
records. It reconstructs the live set from source control and the bound tag.
Each comparison rewrite must read the immutable tag register. A rewritten branch
must have exactly one incoming predecessor, the comparison immediately before
it, and must read that comparison's destination. The checker compares the
installed instructions against this reconstruction and checks retained
instructions in every linked body.

At each reachable counter, the simulation uses equal stores and the same
counter. At a folded branch it also uses the value written by the preceding
comparison. A retained instruction uses the same transition in both runs. A
folded comparison writes the same Boolean and falls through. At the folded
branch, register readback selects the installed jump destination. All modeled
transitions consume one slot. The reachable set is closed under the admitted
successors, so pruned slots cannot execute. The entry cannot be called from
another body with a different tag.

AnTT proves the comparison and branch step laws, identity for a retained
transition, and lockstep for any finite step budget under a common preserved
invariant. The checker generates concrete comparison and branch instances
as well as proofs of live entry, live successor membership and pruned slot
exclusion for each closure. It elaborates them in a fresh cache and replays
them with both stock kernels.

The negative controls change a comparison result, a folded destination,
a retained or pruned record, the linked payload and the static operand.
A seventh mutation introduces a second predecessor at a folded branch.
Each mutation must fail for the corresponding admission condition.

The Python bridge supplies the link between frozen bytes, lowered instructions,
incoming edges and AnTT statements. It also checks the consumer's installed
code. The AnTT lockstep theorem takes preservation of the state invariant as
a premise. The bridge discharges the finite control obligations and relies
on the Machine's register semantics for readback and tag immutability.
Retained instructions are shared transitions, including calls and memory
effects. The proof covers control specialization with the same bound tag
and shared effects. Rattle lowering, the optimizer's execution that generated
the closures, and native execution semantics are outside this certificate.
