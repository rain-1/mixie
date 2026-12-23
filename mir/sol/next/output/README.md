# Byte witness for the relocated client

The output format is 48 unsigned 64-bit little-endian words in arena order, with
no framing. The residual begins at word 65,488, byte offset 523,904, and the
384-byte payload ends at the end of the arena.

From the repository root, with the artifacts from
`make -C mir analyzer-native-test` and `antt` on PATH:

```sh
python3 -B mir/sol/next/output/check.py
python3 -B mir/sol/next/output/check.py --emit > /tmp/mixie-residual.bin
python3 -B mir/sol/next/output/check.py --check /tmp/mixie-residual.bin
```

The check normalizes `Build.Client.returned` and encodes it with an explicit
little-endian layout. It separately invokes the GCC-built, self-optimized
analyzer at `out/stack/analyzer/mixie.so`. The replay starts with a zeroed arena,
performs the self-image call and check, installs the client input in the same
arena, and reads 384 bytes at the cursor returned by the second call. The
negative test flips the high byte of word 1 and requires rejection at byte
offset 15. `--check` also accepts a captured payload from a future native
output build.

## Native trace connection

The insertion point is the successful base case of `compare` in
[`mir/native/Analyzer.antt`](../../../native/Analyzer.antt), reached from
`example` after the second cursor check and all 48 word checks. Pass a pointer
derived from arena local 0 plus 523,904 bytes and the length 384 to a Linux
`write` continuation on fd 1, then return zero only after all bytes have
been accepted. A loop can advance by each successful reply count. Error or
zero-progress replies need an explicit failure path if the wrapper handles
them. The trace predicate should concatenate the acknowledged prefixes of
fd 1 write replies and compare that byte list to the encoded residual. The
upstream Rattle `examples/exprc/specs/Process.antt` functions `bytes_written`
and `output` illustrate this reply-based projection.

## Proof boundary

[`Final.execution`](../../relocated-arena/loaded/src/Final.antt) constructs
the existing wrapper path from loaded memory and supplies `Returned`, including
the final arena and the readback equality at the residual cursor. A byte-level
lemma must connect its word loads to the contiguous little-endian buffer and
carry those bytes through the new continuation. Recheck the changed wrapper
and rebuild the checked ELF before applying executable refinement to the
new trace. A liveness statement would additionally need host assumptions
covering write progress and the existing stack reservation conditions.

The current checked ELF compares the residual internally and exits with empty
stdout. The Python check exercises the GCC replay and serialization under
ordinary execution. Its comparison and mutation test do not establish an
AnTT theorem about the bytes or a Linux write trace for the checked ELF.
