# Generated source recovery replay

From the checkout root on kbld.uk with the stock AnTT commands on PATH:

```sh
taskset -c 2 python3 -B mir/sol/bootstrap/modular/recovery/replay.py
```

Pass `--lib` for a different Rattle AnTT library checkout and `--work` with
a fresh path to retain each proof project and its kernel audit. By default
the replay uses a disposable directory.

The replay uses the small checked FastTake and FastOffsets residual sources
from [derive](../../derive/results/) and the real InstrTable Bytes and
Checksum modules. It exits a publisher process immediately before the
atomic rename, verifies that its temporary file cannot satisfy a read,
and verifies that a fresh publication recovers the original bytes. It
then truncates FastTake and changes the Checksum dependency separately.
Only the affected module falls back to its stock operation in each case.
The Checksum change is a comment so it isolates source identity drift.

Every selection gets a fresh scratch Reader project. The unchanged
[client](../../reuse/Controls.antt) checks its universal substitution law
and thirteen boundary claims. Both stock kernels replay the compiled
closure and show all fourteen claims with no axioms. The fallback modules
adapt the original take, region, and checksum to the client's imports.

Selection happens before elaboration or kernel replay. Cache misses and
digest mismatches can select stock source. A failed elaboration or kernel
audit aborts the replay. A separate core proof is accepted with its
original witness and refused with BoundaryMismatch after changing only
that witness, independently in each stock kernel.

[evidence.log](evidence.log) records the completed replay on kbld.uk.
