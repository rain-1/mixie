# Replaying the optimizer from Linux loader memory

After `make -C mir analyzer-native-test`, run
`python3 -B mir/sol/relocated-arena/check.py` from the repository root.
This checks the generic rules with both kernels in a fresh cache, then
checks the [loaded replay](loaded/src/Lib.antt) against the generated
Build project. The full `make -C mir analyzer-native-verify` target also
replays the loaded theorem with both kernels and [rejects false claims](mutations.py)
about a nonzero initializer and an incremented self-image word.

[LoadedOptimizer.loaded](loaded/src/Lib.antt) begins with any successful
Rattle initialization of the analyzer and Linux input statics. It obtains
the actual arena address and the read-only self-image from the loader.
[AnalyzerZero](../../native/AnalyzerZero.antt) proves that each of the
524,288 arena bytes starts at zero. [AnalyzerReads](../../native/AnalyzerReads.antt)
identifies every self-image load and decodes each little-endian word.
The arena pointer has provenance 1. Writes preserve the image at block 0
and every block after the arena.

The [concrete replay](native-test/src/Lib.antt) constructs two paths in
the installed backend program with a 24-caller bound. Each input copy
uses [Rattle stores](src/Stores.antt) from index 1. The first call
returns the self-image. The second starts from the first output bytes
with the client input overwritten and returns the client residual.
Both readbacks use Rattle loads. The [comparison](src/Compare.antt)
checks the expected streams at the returned cursors and ends at 65,536.

[Final.execution](loaded/src/Final.antt) connects this sequence to the
entry wrapper's actual MIR statements with a 25-caller budget and clean
final memory. The launch theorem discharges the wrapper safety condition.
See [the native result](../../STACK.md#from-the-loaded-arena-to-the-checked-file)
for the scope of the ordinary-exit guarantee.
