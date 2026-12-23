# Replay the generated verifier edits

Use the [direct build](../../../DIRECT.md) to create the audited snapshots and
stock executable in `out/direct`. Generate the plan with the
[control bridge](../bridge/README.md), then run from the Mixie root.

```sh
mkdir -p out/edgeproof3/tmp
TMPDIR="$PWD/out/edgeproof3/tmp" python3 -B mir/sol/bootstrap/edgeproof/check.py out/sw3/edits.json
```

Replay enumerates the typed sites and caller modes, checks their source edges
and recovers the edits by decoding the recorded emitter words against freshly
lowered requests. It reconstructs the MIR from the original listing and
requires exact equality with the independent direct output after omitting
rustc's allocation dump sections. It extracts the lockstep input from the
reconstructed listing, checks it against the typed control audit, and packs the
audited raw typed records. Both proof inputs must match the saved AnTT modules
byte for byte. The checker elaborates the project into a fresh cache and
replays it with the stock new and proved kernels.

Negative checks change the recursive destination in the plan, then change a
call operand, unwind edge, work-limit refusal code and stack check in copies of
the reconstructed listing. The mutations must fail before certificate replay.
The equality check covers bodies outside the mode projection as well.

The checked composition covers the specific generated output that matches the
direct snapshots. It uses the existing typed and lockstep theorems under their
operand, aliasing and shared-effect assumptions. External calls and Rust
effects remain opaque to those theorems. In particular, textual preservation
of refusal and stack checks does not prove Rust's resource-limit semantics.
The snapshot extraction, Python replay and reconstruction, allocation
omission and rustc native code generation remain outside the AnTT proof.
