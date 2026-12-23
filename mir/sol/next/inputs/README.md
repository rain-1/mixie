# Replay independent MIR clients

From the repository root, with the native stack already built, run:

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
export TMPDIR="$PWD/out/expanded/temp"
export ANTT_CACHE_DIR="$PWD/out/front-native-cache"
python3 -B mir/sol/next/inputs/check.py
```

The check requires Linux x86-64, Python 3.10+, GCC, AnTT, the MIR project
mounts and the shared libraries from `make -C mir stack-test`. If you omit
`ANTT_CACHE_DIR`, it makes a fresh temporary cache. It writes generated
projects and residual shared libraries under a temporary directory.

- [add.mir](add.mir) adds the two parameters with u64 wrapping. The native
  residual returns 17 for inputs 11 and 6.
- [select.mir](select.mir) selects the true arm of a known comparison and
  returns the parameters' XOR. The checked residual has no conditional and
  returns 13 for the same inputs.
- Changing the relocated example's result type to Boolean produces a
  well-formed Function expression outside the supported ABI. AnTT must
  report a type mismatch at `reconstructed` before either native
  producer is called. A missing tool or unrelated compiler error fails
  the test.

To replay other trusted AnTT expressions of type `List Function`, pass
their file paths to `check.py`. Each runs through the same admission and
installation checks. `--budget` accepts 0–16 and defaults to 3. The
execution assertions use the two bundled fixtures.

The driver lowers the supplied table and asks AnTT to check exact
reconstruction and the operand discipline. The existing native importer
`out/stack/importer/mixie.so` consumes the event words. The existing
self-optimized `out/stack/analyzer/mixie.so` consumes the checked image
and returns a cursor into its arena. The driver validates the returned
words against both optimization passes, restores the input local numbering,
and checks the exact exported MIR. The fixture return values are measured
using the compiled residuals. The native producer runs use the stack's
GCC shared libraries. The standalone RattleMini ELF is a different entry
point.

## Where to replace the fixed ELF client

[`native/analyzer.py`](../../../native/analyzer.py) copies the relocated
fixture's checked module into `Build.Client`.
[`native/Analyzer.antt`](../../../native/Analyzer.antt) wires that
module into `example`. After the self-image check, `example` copies
`Client.supplied` into arena words starting at 1, passes its length and
`Client.budget` to function 0, and tests the returned cursor and words
against `Client.returned`.

For runtime-supplied clients, the replacement boundary is this second
call. Keep layout lowering, frontend admission and image construction
in the host driver. Supply the checked encoded input, length and budget
through a defined Linux input representation, and validate the bounds
before filling the arena and calling function 0. Check the returned
cursor and expose the corresponding output words through a defined
result representation. The host can then run the same installation
checks on those words. The existing `Build.Client` comparisons and
second-call replay proofs refer to one fixed stream. An ELF with the new
entry requires updated loader and wrapper proofs, including malformed
input, optimizer refusal and result publication, and a freshly checked
executable image.
