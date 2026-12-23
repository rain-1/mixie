# Trust-boundary audit · RIV-65

The checked deliverable is one Linux ELF containing the budget-3
self-optimized analyzer and a fixed relocated client. The ELF checks two
streams internally. The certified client result is 48 words in the final MIR
arena. On ordinary exit the observable result covered by the current theorem
is status zero, under the theorem's launch, host and start premises.

## Input to observable result

| Boundary | Evidence | Remaining premise or scope |
| --- | --- | --- |
| Source to admitted table | The stack driver makes AnTT check reconstruction of each trusted Function expression, layout lowering, and import word equality with `sent`, `fed` and `imported`. The inputs follow-up rejects a Boolean result ABI at `reconstructed`. [Driver](../../../mvp/stack.py) · [Independent inputs](../inputs/README.md) | The trusted AnTT expression is the input specification here. The seed parser, host process and GCC execution do not have a general source-to-executable proof. |
| Producer to installed residual | Kernel equations relate the returned stream to the one-bit solver and the reference pass, and the exported table to the restored original local layout. The analyzer's `fixed` concerns the checked budget and analyzer table. The recursive execution theorems and resource bounds delimit where producer success follows. [Stack](../../../STACK.md) · [MIRSearch](../../../src/MIRSearch.antt) | Native producer output is a candidate until checked. Admission establishes supported form. Bounded producer success additionally requires the relevant resource hypotheses. |
| Backend to exact ELF | `Build.Checked.executable` certifies the image assembled from the checked pieces. AnTT normalization and a full byte comparison bind the file on disk to `image`. A midpoint bit change and a one-byte truncation each fail that comparison. [Image verifier](../../native-optimizer/verify-image.py) · [Kernel replay](../../../native/recheck.py) | Trust the loaded sources and theorem statements, the kernel implementations and enabled native extensions, and the normalization and byte binding. A comparison alone trusts the project and any cache used by the normalizer. |
| Loaded image to result | `Final.execution` constructs the depth-25 wrapper path from initialized memory, including readback. `Final.ready` discharges source safety. `Final.runs_as` and `Final.normal_exit` relate the exact file to the modeled launch. The latter takes a reachable state with an `exited n` snapshot and concludes `n ≡ 0`. [Final](../../relocated-arena/loaded/src/Final.antt) | The checked file embeds both input streams. The second returned stream remains internal. The 384-byte little-endian witness comes from the GCC shared-library replay, which is a separate executable artifact. [Output driver](../output/check.py) |

## Open assumptions ranked by impact

1. **Artifact identity and semantics.** A portable manifest without an
   independently obtained pin checks self-consistency. The check below
   demonstrates that an altered file fails under the original manifest and
   passes after resealing, while the original pin rejects the resealed
   manifest. This is a manifest-check counterexample on a minimal inert
   fixture. The portable replay additionally checks theorem closures and
   normalizes the bundled image. The verifier, toolchain and theorem types
   still need trusted provenance when using a bundle from elsewhere.
   Both-kernel agreement and empty transitive axiom lists reduce the proof
   trust surface while retaining the kernels and native extensions.
   [Portable certificate](../certificate/README.md)
2. **Resource adequacy and progress for ordinary exit.** The initialized MIR
   admits a two-step path ending in `aborted stack_overflow` before either
   static lookup. This is a counterexample to unconditional source success,
   with no implication that a particular legal Linux launch takes that
   path. The stack audit reproduces 5,552 bytes of sufficient guard
   headroom for the surveyed depth and call graph and 5,560 bytes including
   scratch. Both start immediately before the wrapper call. A resource
   theorem linking Linux startup to that headroom and the generated
   reservation checks remains open. Fair progress and transfer of
   termination to the modeled target are separate open arguments. Physical
   execution also relies on the correspondence between the platform and the
   Rattle models. [Overflow witness](../termination/src/Overflow.antt) ·
   [Stack audit](../stack/README.md) · [Termination](../termination/README.md)
3. **Runtime input and external result.** The two follow-up clients exercise
   importer and optimizer shared libraries and checked residuals. The ELF
   still supplies the compiled-in client length, budget and words. The
   output check compares 384 bytes and rejects a mutation at offset 15.
   A runtime protocol requires checked decoding and refusal behavior and a
   rebuilt wrapper with a proof relating acknowledged write replies to
   the final bytes. [Wrapper](../../../native/Analyzer.antt) ·
   [Input boundary](../inputs/README.md) · [Output boundary](../output/README.md)

The [profile](../profile/README.md) changes the import closure in a
temporary copy of a separate checker proof. Its timings concern that
workload. [Discovery](../discovery/README.md) exercises a Scheme
proposal with a finite oracle. Both investigations operate outside the
checked ELF build and its optimizer correctness theorems.

## Reproduce

From the repository root, reuse a native build from
`make -C mir analyzer-native-verify`. Put the pinned AnTT tools on
`PATH`. The check uses temporary copies for mutations. It also needs
GNU objdump and the existing stack shared libraries.

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
python3 -B mir/sol/next/audit/check.py
python3 -B mir/sol/next/audit/check.py --clients --proofs --host
python3 -B mir/sol/next/audit/check.py --model /path/to/x86-run
```

The default run checks the normalized image, byte mutations, manifest
behavior, disassembled stack estimates and residual serialization.
`--clients` adds the two separate inputs and the rejected ABI.
`--proofs` replays the overflow claims with both kernels.
`--host` runs a temporary copy of the exact checked bytes and checks
for exit zero and empty stdout and stderr. The optional model matrix
distinguishes launch refusal at a stack limit of zero from a program
exit at positive limits. These executions sample concrete launches.

The audit replay matched all 65,536 bytes of the local ELF and ran
those bytes successfully on the Linux host. The rebuilt client fixtures
returned 17 and 13 for inputs 11 and 6. Both kernels replayed 112,008
items for the two overflow conclusions and reported empty axiom lists.
The modeled launch matrix reproduced refusal at 0 MiB and silent exit
zero at 1 MiB and 8 MiB for both placement seeds, with 1,878,080
steps for seed 61 and 1,878,104 for seed 62.
