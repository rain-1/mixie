# Replaying the optimizer at a relocated arena

After `make -C mir analyzer-native-test`, run
`python3 -B mir/sol/relocated-arena/check.py` from the repository root.
The driver checks the generic rules with both kernels in a fresh cache,
then checks the [concrete specialization](native-test/src/Lib.antt)
with AnTT against the generated Build project. The full
`make -C mir analyzer-native-verify` target includes both steps.

[Memory.Base](src/Memory.antt) fixes the leading block and an aligned
arena address whose 524,288 bytes fit below the address-space limit.
The arena pointer has provenance 1. The memory rules preserve block 0
and every block after the arena. [Initial.copied](src/Initial.antt)
establishes the input word view after overwriting the empty arena from
index 1. [Bridge](src/Bridge.antt) transfers a successful recursive
execution to a program that preserves the optimizer functions.

The specialization's `both` theorem uses the actual backend program
with its appended main. It constructs two paths with a 24-caller bound.
The first reads back the self-image at the returned cursor. The second
starts with the first output bytes, overwrites the client input and
reads back the client residual at the new cursor. Both readbacks use
Rattle memory loads. The input copies are functional byte overwrites.
Proving the wrapper performs those copies and the exit checks from the
[loader's result](../../native/AnalyzerLoader.antt) remains open.
