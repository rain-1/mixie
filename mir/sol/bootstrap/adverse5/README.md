# B1 translation validation checks

From the repository root, pass a sealed accumulator and stack run directory.

```sh
python3 -B mir/sol/bootstrap/adverse5/check.py "out/sw4/$(cat out/sw4/latest.txt)"
```

The check loads first-, second-, and third-projection packets through the sealed
store. It uses the original packets and individually restored static and branch
instructions as positive controls. It checks request binding and budget,
packet metadata and length, variant signature, wrong constants and branch arms,
and replacements for emit, load, and checked add. Instruction edits update the
encoded variant length so that the instruction validation sees well-formed
variants.

Every case runs both `translation.verify` with the original issued request
and `runner.decode` with the packet alone. The issued-request check rejects
a different request budget, while standalone decoding accepts the internally
valid budget. The check leaves the sealed artifacts untouched.
