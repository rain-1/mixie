# A verified native Mixie example

**If the generated Linux x86-64 executable exits normally under Rattle's
model, its exit code is 42.** [Exit.normal_exit](native/Exit.antt)
proves this for every reachable snapshot of the certified file. It
also holds with arbitrary permitted argument and environment strings.
The example runs the following closed calculation.

```text
Words kernel(pointer, a, b)
    r5 = wrapping_add_u64(a, b)
    return r5

MIR main() -> u8
    return truncate_u8(kernel(null, 19, 23))

Linux process exit status
    42
```

[Whole.antt](native/Whole.antt) constructs the actual two-function
program. The kernel comes from [Mixie's self-optimized compiler
path](UNIFIED.md). The zero-argument entry wrapper is handwritten
MIR. Rattle's bootstrap backend, RattleMini, compiles and links both
functions and the runtime. No C compiler participates in this path.

## Reproduce

Use the sibling Rattle checkout described in [setup](README.md#reproduce).
The tested upstream revision is `3237c1496`. Use a Linux x86-64 machine
with Bash, GNU core utilities, Python and the two AnTT executables.

```sh
make -C mir tools           # if the AnTT tools have not been built
make -C mir native-verify   # includes native-test and both kernel rechecks
cat out/native/report.txt
out/native/mixie
echo "$?"                  # 42
```

A cold build loads roughly two thousand AnTT modules. Allow several
minutes and several GB of memory. The shorter `make -C mir native-test`
regenerates the ELF, checks the surface proofs, compares the normalized
bytes, tests a mutation and executes it. Use `native-verify` to also
recheck the kernel terms. The build regenerates Rattle's standard
ignored mounts under its `rattle/build` directory. It leaves Rattle's
source tree unchanged. The published project in `out/native` contains
absolute mount paths, so rebuild after moving either checkout.

## What connects the source to the exit code

1. **Specialization.** [UnifiedCompiler.words](src/UnifiedCompiler.antt)
   proves equality to the existing Words compiler for every code tree.
   [SourceProof.generated](native/SourceProof.antt) combines this with
   the supported-opcode proof. The result is exactly the MIR pass's
   version of this kernel. `preserves` uses `Program.function-law` to
   equate its Rattle denotation with the opcode-dispatching source for
   every generic argument list, value argument list and expected type.
   [EndToEnd.kernel](native/EndToEnd.antt) locates this function at index
   1 of the program used for execution.
2. **Actual bytes.** Rattle's generated `Compiled.compiled` expects
   evidence that every piece was computed. [certificate.py](native/certificate.py)
   partitions the ELF using the survey's piece lengths and reads each
   little-endian word from the file. The generated
   `out/native/src/Checked.antt` proves each word list equal to the
   corresponding backend computation and proves the count and all
   in-range indices, including empty pieces. `Checked.executable`
   applies the upstream theorem to that evidence. The hints use
   transparent record constructors in place of two opaque survey
   helpers. The theorem checks the supplied hints and recomputes the
   pieces. No upstream definition or proof rule is changed.
3. **MIR safety.** Rattle requires safety of the launched MIR program.
   [Execution](native/Execution.antt) checks the computed kernel against
   a small explicit MIR body by definitional equality. It proves that
   the entry follows a finite sequence of calls, reservations and
   returns. [Safety](native/Safety.antt) preserves this invariant across
   *all* machine steps, including pauses. The bound 8 measures remaining
   thread operations in this proof. It imposes no time limit on paused
   runs. [Clean](native/Clean.antt) proves that static loading never
   creates a block eligible for thread-local cleanup.
   [Launch](native/Launch.antt) uses Rattle's Linux input loading proof
   to exclude an initial fault for any permitted placement. Every
   terminating MIR outcome is a return of 42 or a stack-overflow abort.
4. **Machine code.** [Runs.runs](native/Runs.antt) discharges
   the backend's safety premise for valid launches. From its `RunsAs`
   result, [Exit.normal_exit](native/Exit.antt) takes a reachable
   machine snapshot, obtains an explaining MIR run and rules out any
   normal exit other than 42. A bit flipped at byte 21,808 of this
   build invalidated the proof for piece 6. The test discovers the
   kernel offset from the new survey on each build.

## Trust and limits

The observed build had 12 pieces, 28,672 bytes and no overflow stubs.
The build compares every byte on disk with `antt nf Checked.image`
before execution. File I/O, that comparison, Python and shell commands,
and the physical host remain outside the proof. The proof is about
the literal image and the upstream semantics. It assumes Rattle's
`Launch-valid`, `IsHost`, `IsStart` and reachability conditions. Processes
can be killed, denied stack space or paused. The normal-exit theorem
makes no unconditional termination claim.

[recheck.py](native/recheck.py) follows upstream's
`bootstrap/recheck/recheck.sh` policy. The complete library contains
declarations for excluded middle and choice. The bulk checker permits
those two names, then the driver **requires an empty axiom list** for
the transitive dependencies of both `Build.EndToEnd.kernel` and
`Build.Exit.normal_exit`. The latter includes `runs`, the safety proof
and the checked image. The kernels trust the standard native extensions
for naturals, characters and strings. In the tested build both kernels
checked 123,583 items. The native exit theorem depended on 69,616
other items.

The [native packed evaluator](PACKED_NATIVE.md) extends this approach
to all six evaluator functions and a writable arena. Running the whole
DP optimizer inside one native driver and proving a general native
result for DP programs remain separate milestones. Existing C/GCC
benchmark results retain their [original proof boundary](WORDS.md).
