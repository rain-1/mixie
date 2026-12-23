# Effectful first projection

Run from the repository root with Python 3 and the generated
`out/sw3/s1.bin` from `mir/sol/bootstrap/selfapply/stages.py`.

```sh
python3 mir/sol/bootstrap/first/check.py
```

All clients bind the same B1 interpreter image. The image accepts five
static opcode/operand pairs and one runtime accumulator. Each slot can load
through the accumulator, add a literal, emit the accumulator, skip the next
slot when the accumulator is zero, return, or refuse. Falling past the last
slot refuses. The read and write spans and their backing memory are runtime
arguments. Emitted words commit only on return.

The harness supplies the client words to the generated S1 graph via
`selfapply/generated.py`. It decodes and validates the resulting linked
residual, checks that the static signature is fully bound, and walks the
residual control-flow graph starting at its entry. It counts reachable opcode
tests rewritten to unconditional jumps separately from opcode tests in
unreachable blocks. The latter still occupy slots in the residual image.
Reachable skip decisions preserve their input-dependent branches.

Three client instruction sequences and ten runtime cases compare the
residual and the unspecialized B1 interpreter against an independent
accumulator-machine evaluator. The checks compare the status, return value,
committed length, and entire memory, including rollback after refusal,
capacity exhaustion, and overflow and untouched memory after a bounds error.

The adapter verifies the recorded S1 digest before use. Run
`make -C mir source-selfapply` to build the stages, verify the manifest
and execute these cases in order.
