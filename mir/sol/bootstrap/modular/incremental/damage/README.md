# Stock-cold object damage recovery

RIV-246 exercises the integrated verifier in fresh processes. The check copies
the optional seed into a new private run directory, verifies all 177 seed
objects, deletes `SolBootstrapABI.oantt`, and overwrites `SegCert.oantt` with
invalid bytes. The repair must restore 175 objects and check only the ABI and
SegCert roots. Both kernels must audit all 177 objects and the persistent
copies of the damaged objects must match their pinned digests. The next
invocation must restore all 177 objects, schedule no roots, and pass both
kernel audits again.

Run on the build host with the pinned scale environment loaded:

```sh
taskset -c 5 python3 -B modular/incremental/damage/check.py \
  "$ROOT/mixie/mir/sol/bootstrap/modular/incremental/verify.py" \
  "$ROOT/i13-damage-run" --seed "$ROOT/inc-pilot/state"
```

Choose a fresh run directory each time. Omit `--seed` to build a fresh
stock-cold seed through the same verifier before injecting damage.
`observed.json` records the copy-based run.

The recorded run used verifier checkout 9405f00.
