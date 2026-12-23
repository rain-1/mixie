# Agreement for the two-word AnTT literal check

The proved kernel's `chars::all_scalar` accepts a vector of two scalar
candidates exactly when the specialized Rust check returns `true`. For
every pair of unsigned 64-bit inputs, `unsigned-agreement` identifies the
modeled kernel result as a normal return when the residual is true and as
`Stop::No(19)` (`INVALID_LITERAL`) when it is false. The underlying
`agreement` theorem holds over all natural numbers, so it requires no
enumeration of the machine-word domain. The traversal and residual both
short-circuit on the first invalid word.

Run from the Mixie root.

```sh
python3 mir/sol/checker-proof/check.py
```

The driver runs the [compiler trace and differential check](../checker-trace/README.md),
compares the checked-in trace and residual to the regenerated artifacts, and
checks the traversal's concrete loop control, element order, and typed
refusal against the trace. It translates the kernel's scalar predicate
directly from its MIR, compiles the residual to MIR, and translates both
residual functions. The driver requires those translations to match
`src/Model.antt`, then checks `src/Lib.antt` with a fresh cache and
replays the four agreement claims in both AnTT kernels. The sibling Rattle
checkout needs its release `antt` and `antt-core` binaries and the same
Rust toolchain and cached dependencies as the compiler trace. To reuse a
compiler dump from the trace driver's `--dump-mir` option, pass it to the
proof driver with `--kernel-mir`.

The proof concerns the two-element traversal after compiler MIR translation.
The Python translator and loop-trace checker are trusted for that translation.
Unsigned MIR comparisons are modeled by natural-number order on the
word's unsigned value. The proof uses the trace's assumptions about vector
length and indexing, 64-bit indices, and successful boxing and typed unwind.
It leaves compiler correctness, other vector lengths, the surrounding
inference and checking call sites, and the rest of the AnTT checker
outside the formal coverage.
