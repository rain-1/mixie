# Specializing AnTT's existing checker

This experiment builds a complete `antt-core` with specialized versions of
the **proved kernel's evaluator**. Proofs, declarations, recursive calls,
memory and the global environment stay dynamic. The static input is the
Boolean reduction mode selected by the kernel itself.

## Reproduce

Use the [pinned checkout and AnTT tools](README.md#reproduce) on x86-64
Linux. The Rust driver uses compiler internals from the checkout's
`nightly-2026-08-15` toolchain. From the Mixie root run

```sh
(cd ../rattle/antt && rustup component add rustc-dev)
make -C mir tools
make -C mir direct
```

Use `make -C mir direct-probe` to include GDB breakpoints at both
specialized normalizers. This needs permission to debug a child process.
The direct build lives in `out/direct/`, including its own Cargo target,
a stock binary, the specialized `antt-core`, MIR listings and logs.
The sibling checkout and its installed checker stay unchanged. Select
the specialized kernel explicitly when using the new binary.

```sh
out/direct/antt-core --kernel proved path/to/Example.core.antt
```

The ordinary `make -C mir verify` rechecks the saved site, graph and
typed translation proofs with the other modules. The direct target
also rebuilds the kernel, regenerates all three certificates, tests
mutations and checks a fresh proof cache. It needs rustc-dev.
The build stages the binary as `candidate`
and replaces `out/direct/antt-core` only after all requested checks pass.

## Finding the MIR

Rattle's [bootstrap](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#bootstrapping)
links AnTT as Rust code. Its [build rules](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/bazel/antt.BUILD.bazel)
compile the kernels as Rust crates. Rattle's `mir` command exports a crate
compiled by the Rattle frontend. It cannot recover MIR for Rust code
already linked into the executable.

I tried the Rattle frontend's Rust dialect with the stage 5 library
interfaces from the pinned bootstrap. The kernel requires the store and
wide crates. The store uses `#[repr(C, packed)]` in `store/src/pool.rs`,
which the frontend rejected. The wide crate also needs `num_bigint`.
Changing the layout to get past the parser could change the store's
behavior.

The [AnTT kernels](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/README.md#trusted-base)
have separate implementations. The default fast kernel is `antt-judge`.
The second kernel uses `antt-proved-kernel` and runs behind
`antt-core --kernel proved`. This is the kernel used in the earlier
[packed experiments](PACKED.md). Cargo can expose its Rust MIR directly.

```sh
(cd ../rattle/antt && cargo rustc --locked -p antt-proved-kernel --lib -- --emit=mir)
```

Rust MIR has a graph of basic blocks. Rattle MIR uses structured bodies.
The [new driver](direct/driver.rs) transforms Rust MIR in memory and
projects its mode decisions into [Rattle proof obligations](src/Direct.antt).
There is no requirement to implement dependent type checking in Mixie.

## What changes in the executable

In [the upstream evaluator](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/kernels/proved/kernel/src/eval.rs#L32-L51),
`opened` calls `normal` with `eager = false`. It avoids unfolding definitions,
hypotheses and Kan operations. `whnf` passes `true` for head reduction.
That bit flows through the evaluator, its recursion guards, advice and
code execution. In `advance`, for example, the bit decides whether to
enter a definition's implementation. Both versions still inspect the
dynamic function tag.

1. [The build](direct/build.py) selects 37 simple function signatures
   with an `eager: bool` argument. In an isolated source copy it appends
   private placeholder signatures so rustc allocates two function IDs per
   original. These provide names and types. The original implementation
   of every selected function comes from rustc's `optimized_mir` query.
2. [The Cargo wrapper](direct/wrapper.py) intercepts only the proved
   kernel crate. It asks rustc to print MIR before specialization and
   the driver to emit the residual MIR while building the real crate.
   Both use the same source copy, with MIR inlining disabled.
3. The driver checks signature equality up to bound variable names and
   rejects writes or address-taking of the mode. It copies the full original
   MIR into each version, keeps its ABI and replaces switches on the mode
   by direct jumps. At a direct call, a literal or a forwarded known mode
   selects the callee version. Unknown arguments keep the dynamic entry.
   Other operands, unwind paths and return destinations stay in place.
4. Both modes traverse the cycle
   `normal → knot::eval_force → force → chase → normal`. Function IDs are
   allocated before specialization. Rewriting an edge needs no recursive
   expansion, and the original stack check in the knot remains.

For example, the Rust MIR of `eval::advance` tests `_4` at block 15.
Version 0 jumps to block 17 and version 1 jumps to block 16. The
corresponding Rattle argument index is 3 since Rust reserves `_0` for
the return place. All original blocks retain their numbers, including
blocks no longer reachable through that test.

## Verification and trust

[The listing comparison](direct/validate.py) reconstructs the permitted
edits from the two emitted files independently of the driver's trace.
It compares each version to its original, checks the selected argument
slot against debug information, and requires unchanged text elsewhere.
It ignores separately printed allocation hexdumps. It produces
[153 site proofs](src/DirectSites.antt) from observed destinations.
Function numbers are zero-based in sorted order of `out/direct/policy`.

| Changed sites | Count | Checked property |
| --- | ---: | --- |
| Mode tests | 24 | The chosen successor has the same Rattle execution tree under the mode fact for arbitrary successor bodies. |
| Literal calls | 15 | The target retains the callee identity and receives the specified mode. |
| Forwarding calls | 114 | The caller's known mode justifies the callee entry fact, including when argument positions differ. |

The 15 literal calls count four copied sites inherited from the generic
bodies. The driver's trace records each original edit once. The proof
file covers every resulting site. [Direct.call-safe](src/Direct.antt)
uses the transferred fact with [Program.at-entry](src/Program.antt) for
an arbitrary Rattle function table.

[The whole-graph proof](LOCKSTEP.md) connects these edits across 671
source blocks. It proves equality of the observable state and events
at every step, for arbitrary recursion depth and shared memory effects.
The [typed MIR audit](direct/audit.rs) checks the structure of the edits
inside rustc. [The integration test](test_direct.py) compares that
audit with both listings and checks the generated graph certificate.
The [typed translation proof](TYPED.md) also starts from the underlying
operands and function IDs and proves agreement of both executions.

Stock and specialized checkers must accept the same nine judgments
and reject the other 28 with a type mismatch. The test rechecks a fresh
project cache with both stock kernels and the specialized proved kernel.
The optional GDB run checks that the linked code reaches both versions.

**Proof boundary.** The proof covers the complete transformation on the
exported typed control of the evaluator. The [remaining assumptions](TYPED.md#remaining-trust-boundary)
include the extraction, Rust semantics of unchanged operations and
native code generation. Stack use, resource limits and performance can
change. The finite Futamura projections do not cover the native driver.
The fast kernel and the default `antt check` executable are untouched.
