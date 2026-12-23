# Self-application of the source optimizer

Run `make -C mir source-selfapply` with the [bootstrap toolchain](../README.md).
The artifacts are under `out/sw3`. Preserve the stage manifest for comparison
across builds. The [binding checker](../binding/README.md) can verify an
existing run without replacing its manifest.

## What runs

[optimizer.rt](optimizer.rt) is an ordinary Rattle entry. It accepts a
policy word, a dynamic request and disjoint output and work slices. Policy
0 refuses, 1 folds equality and inequality, and 2 folds equality only.
Graph requests specialize a compiled function on its immutable first
u64 argument. B1 requests enter the linked worklist and variant emitter.

1. Compile the same sources into a native diagnostic driver and production
   MIR. Link from `optimizer::specialize`. Serialize its complete reachable
   function and declaration table, including analysis and emission.
2. Give the native executable that image and the value 1 for its policy.
   The Rattle pass evaluates comparisons, checks non-fallthrough entries
   to tests, changes proven tests to jumps and computes reachability.
   It returns the entire S1 image. The driver reports words as decimal
   integers with a checked count. The stage files use little-endian u64.
3. Decode S1 using only those returned bytes. The [graph machine](graph.py)
   runs the resulting instructions with the fixed parameter installed.
   Supply the same S0 graph and value 1 to S1 to obtain S2. Compare the
   images byte for byte. Also respecialize each returned image on itself.
4. Only then compile [two new Rattle clients](clients.rt). Exercise S0,
   S1 and S2 on changes of static arguments, dynamic branches, writes,
   refusal and overflow. Compare to independent expected results. Run a
   B1 client with three different bindings through all three stages too.

On the pinned build the image contains 7,619 words. The 671 entry slots
include policy tests at PCs 1 and 303. Both become jumps and 11 unreachable
slots become traps. The payload retains the original instructions for
checking, so the byte length stays constant. S1 and S2 reached identical
bytes and the separate client suite made 123 behavior checks.

## Format and limits

A graph request is `[3, fixed, fuel, image...]`. An image begins with
`[4, slot_count, has_binding, fixed, entry_id, payload_bytes]`. Each slot
has four words. Tag 0 executes an untouched instruction, 1 and 2 describe
equality and inequality, 3 and 4 encode a binary branch and a jump, 5
assigns an emitted Boolean literal, 6 ends a path and 7 traps. A packed,
checksummed Rattle unit follows, padded with zero bytes. Its contents
supply all helper bodies and the original instructions at unchanged slots.
The loader validates changed records and rebuilds control from the returned
image. No schedule or chosen successor is an input to specialization.

Only binary branch graphs with a read-only leading u64 parameter are
supported by this pass. Calls to helpers retain their original code.
The host supplies serialization, the production compiler, the checked
loader and the [Python MIR execution backend](../lowering/README.md).
The first stage is native and the returned stages are interpreted. This
is policy self-application. Generating a compiler with the interpreter
itself bound as data remains a separate milestone. The diagnostic build
uses `--unproved`; tests and translation checks do not prove the compiler.
