# Source-Futamura evidence binding

From the repository root, build a sealed run and check it against the recorded evidence.

```sh
make -C mir source-futamura
run="out/sw4/$(cat out/sw4/latest.txt)"
python3 -B mir/sol/bootstrap/bind5/check.py "$run"
python3 -B mir/sol/bootstrap/bind5/test_check.py "$run"
```

The checker pins the run manifest and every artifact to
`../futamura/results.json` and `../futamura/stages.json.xz`. It matches
the recorded source hashes, compiler executable, native driver, and MIR
revision and reconstructs the linked projection graph from the six MIR units
in `out/sw4`. Set `RATTLE_BIN` to the same executable used for the build if
it differs from the repository default.

The checker verifies the exact artifact set and ordered parent commitments
for the generator, both interpreters, both routes to each frozen compiler,
and all 18 emitted targets. It checks each closure against its source graph
and bound operand, and decodes each target against its exact interpreter and
client program. Compiler and build evidence come from the current workspace.
Run the checker before replacing the build output in `out/sw4`.

This check binds artifacts to a recorded build. The `source-futamura` build
also executes the clients and compares their results and memory effects.
An intentional source or artifact update requires refreshed reviewed
Futamura evidence before this check can pass.
