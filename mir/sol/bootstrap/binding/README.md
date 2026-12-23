# Bootstrap stage binding

Run from the Mixie root with the sibling Rattle checkout and the same compiler
used to build the bootstrap. The following commands build the ordinary driver
and MIR, create the stage images, record an evidence baseline, and verify it.

```sh
python3 -B mir/sol/bootstrap/selfapply/compile.py
python3 -B mir/sol/bootstrap/selfapply/stages.py
python3 -B mir/sol/bootstrap/binding/check.py --record
python3 -B mir/sol/bootstrap/binding/check.py
```

With a completed bootstrap in `out/sw3`, start at the record command to capture
that run. Preserve `out/sw3/stage-manifest.json` across subsequent runs to compare
against that baseline. The verifier leaves the artifacts and manifest untouched.
Use `--record` when you intend to establish a new baseline. It replaces the prior
manifest only after the replay and negative controls pass.

The manifest records the Rattle revision from the common MIR header, the current
compiler executable, bootstrap source and harness files, Rattle library sources,
build and replay entry points, policy, fixed argument, fuel, and byte lengths and
SHA-256 digests of the driver, interfaces, MIR, and stage images. The replay
reconstructs S0 from the MIR. It submits the S0 request to the native driver for
S1 and to the installed S1 graph for S2, checking successful statuses, exact
word cursors and exact output bytes before checking S1/S2 byte stability. The
negative controls reject substituted and stale stage bytes, changed parameters,
a stale compiler revision, a truncated cursor and exchanged producer records.
Stable S1 and S2 have identical bytes, so exchanging the files is undetectable.
Their producer records and replay bind the edges.

This is local reproducibility evidence for the given build outputs. Recording
captures the input files and executable present at replay time. It does not
independently rebuild the driver or MIR, establish that the compiler executable
produced those artifacts from the captured sources, prove equivalence of the
optimizer, or authenticate a manifest from an untrusted source.

[Example manifest](example.json) records the first verified run. It is
evidence for that build. The local verifier reads its own recorded baseline
in `out/sw3` so toolchain and environment changes remain visible.
