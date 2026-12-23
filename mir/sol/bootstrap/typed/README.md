# Typed verifier graph export

The export covers the proved evaluator's recursive eager force/reduce path,
including its callers and the full direct checker control used for comparison.
It includes the original provider bodies and all generic, cold and hot bodies
from the direct build.

Run from the Mixie root with the sibling AnTT checkout, pinned Rust toolchain
and cached Cargo dependencies required by [the direct build](../../../DIRECT.md).

```sh
mkdir -p out/typed3/tmp
TMPDIR="$PWD/out/typed3/tmp" python3 -B mir/direct/build.py
TMPDIR="$PWD/out/typed3/tmp" python3 -B mir/sol/bootstrap/typed/export.py out/typed3/graph.json
TMPDIR="$PWD/out/typed3/tmp" python3 -B mir/sol/bootstrap/typed/check.py out/typed3/graph.json
```

The last two commands can use an existing direct build. Pass `--direct` to
read its snapshots from another location.

The version 1 JSON object has `input` and `output` tables. Each row gives the
physical rustc identity, logical name, generic or specialized mode, argument
and result types, protected-local access set, and zero-based mode argument
slot. Type IDs are local to the compiler run. Type `"0"` denotes Bool.
Block numbers and local numbers use the compiler's numbering. Each block
retains its cleanup flag, its structured typed terminator, the typed audit's
control projection and its exact MIR text. The header and footer fields
preserve the function signature and declarations for a lossless reconstruction
of each original listing body.

For example, `knot::eval_force` block 0 includes the stack check, and block 1
invokes `eval::force` with its fourth argument forwarded unchanged. In
`eval::force`, block 1 forwards eager to `eval::chase` and retains return
block 2 and cleanup block 11. The mode switch in `eval::advance` block 15
copies local 4 and selects block 17 for false or 16 for true.

Export reuses the independent listing comparison and the direct typed audit.
It decodes the Rust type and operand dump, checks internal call signatures,
validates successors and cleanup targets, and independently derives each
audit control row from its typed terminator. The replay compares the supplied
export with a fresh reconstruction, including the complete text of shared
effects. It checks 44 original bodies with 671 blocks and 118 output bodies
with 1,859 blocks. Its seven mutations cover a mode slot, a callee, a
forwarded operand, cleanup redirection, a cleanup flag, a mode-switch arm
and the stack-check effect.

The exporter relies on the direct build's rustc audit for the correspondence
between typed records and exact MIR statements. Internal evaluator calls
and control are interpreted by this fixture. Rust statements and external
terminators, including refusal and stack checking, remain opaque effect
payloads. The mode graph is suitable for a source-specializer consumer that
retains those payloads and edits only supported control. The direct baseline
output is a comparison fixture. This export does not certify or install a
replacement checker.
