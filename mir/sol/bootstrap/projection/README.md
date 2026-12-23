# Effectful first projection fixture

Run from the Mixie root with the production compiler in `.tools/rattle` and
the Rattle checkout beside Mixie.

```sh
mkdir -p out/expanded/temp
PATH="$PWD/../rattle/antt/target/release:$PATH" \
TMPDIR="$PWD/out/expanded/temp" \
python3 -B mir/sol/bootstrap/projection/check.py
```

The Python specializer binds the code slice of [the inventory interpreter](../inventory/execute.rt).
It reads the interpreter's opcode arms, substitutes each instruction's known
operands, and emits ordinary Rattle source. Each residual takes an input slice,
an output slice, one dynamic word, and fuel. It shares the interpreter's commit
routine and preserves a fuel charge per executed instruction. The residual
selects a block by program counter. Inside the block, register-dependent branch
conditions, slice loads, checked arithmetic, and staged writes still execute at
runtime.

The simulation invariant at each instruction boundary is equality of the program
counter, registers, remaining fuel, staged prefix, and output. A residual block
executes the same arm with the current instruction's literal operands. It
advances or redirects the counter as in the interpreter and makes the same
status and commit decision. The inventory ABI covers validated images with one
dynamic input, two registers, two staging slots, and disjoint borrowed slices.
The general reference agrees within that scope when each execution attempts at
most two writes or the output capacity is at most two words. The inventory ABI
has its own capacity limit for a third write into a larger output slice.

The three programs in [heldout.json](heldout.json) are separate from the
original inventory and golden fixtures. The specializer has no program-specific
templates. Twelve cases compare the full status, value, and write count and
the complete output slice with both adjacent sentinels. They cover successful
writes, both outcomes of dynamic branches, a back edge, late refusal,
exhausted fuel, insufficient capacity, read bounds, and checked overflow.
The harness checks both the original interpreter and every residual against
the Python reference in production MIR interpretation and an unproved native
build.

The linked production MIR check sees `Rvalue.VariantOf` and `inventory::Insn`
in the interpreter. It finds neither in any residual and counts one dynamic
comparison in the residual entry for each bytecode branch. The generated source,
MIR, and native executable are under `out/sol/bootstrap-projection/`.

This fixture uses host-side generation. Running the first projection through
the compiled bootstrap specializer S and using S for later projections
remain separate milestones.
