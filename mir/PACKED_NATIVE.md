# Mixie's recursive evaluator in a verified x86-64 executable

RattleMini compiles all six functions of [Mixie's packed evaluator](mvp/mixie.word),
a Linux entry point, a writable arena and the runtime into one ELF.
[Observed.observed](native/packed/Observed.antt) connects the file to a
tree computation. **Every normal exit of this file in Rattle's model
returns 11, the left child of the pair produced by the interpreter.**

## Run it

Use the [sibling Rattle checkout](README.md#reproduce) and a Linux
x86-64 host. The tested upstream revision is `3237c1496`. Run from
the Mixie repository root.

```sh
make -C mir tools                 # if the AnTT tools are missing
make -C mir packed-native-verify
cat out/packed-native/report.txt
out/packed-native/mixie
echo "$?"                        # 11
```

The shorter `packed-native-test` rebuilds the executable and proof
project, checks the surface proofs, compares the normalized bytes
with the file, checks two corruptions and runs the unmodified ELF.
`packed-native-verify` also runs both kernels on the generated project
and its dependencies. The [arithmetic example](NATIVE.md) remains
available through `make -C mir native-verify`.

## What runs inside the executable

[Whole.antt](native/packed/Whole.antt) initializes a 128-byte static
and appends a handwritten MIR entry point at function ID 6. The code
below uses tree syntax for the packed input and pseudocode for main.

```text
input   = pair(walkL, walkR)                # handle 11
program = branch(form(9), input, arg)       # handle 12
static  = input
dynamic = input

main()
    arena = address_of_static(0)
    root  = evaluator(arena, 12, 11)
    return u8(arena[root] >> 32)
```

The evaluator traverses the dynamic tree. At each of its three nodes it
folds the static tree. A leaf fails the form test and returns the current
dynamic input. A pair passes and constructs a pair of the two recursive
results. The last call returns handle 15. The initial free cursor of 13
advances to 16. The wrapper reads word 15 after the recursive calls have
returned. Extracting the low byte of its left handle gives 11.

| Arena index | Initial meaning | Final observation |
| --- | --- | --- |
| 0, 1 | Next free word 13 and static input 11 | 16 and 11 |
| 2–7 | Scratch space | Six evaluator slots |
| 8–10 | `arg`, `walkL`, `walkR` | Unchanged |
| 11–12 | Input and program | Unchanged |
| 13–14 | Free | Pairs with children (9, 9) and (10, 10) |
| 15 | Free | Pair with children (11, 11) |

[Trace.coverage](native/packed/Trace.antt) counts calls in the checked
derivation, including the entry call. The six counts sum to 51.

| Function ID | 0 main | 1 static | 2 evaluate | 3 hits | 4 apply | 5 alloc |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Invocations | 3 | 9 | 24 | 9 | 3 | 3 |

## What the proof says

For every valid launch, compatible host, valid starting process,
allocator and reachable process snapshot, if the snapshot has status
`exited n`, the following hold. Here `w` and `r` are the final word
memory and handle in the checked evaluator derivation.

```text
Rep w r (interpret program input input)
interpret program input input = pair(input, input)
r = 15
n = left(w.ram[r]) = 11
```

The result about the tree and its encoding is in the source semantics.
The native observation is the exit code. This theorem does not expose a
complete native heap snapshot. It allows stuttering, stack exhaustion
and external termination.

1. **Compiler and MIR.** [packed.py](native/packed.py) uses the existing
   wide-handle bootstrap path, then asks AnTT to check the reified
   functions against the Word programs. [EndToEnd.generated](native/packed/EndToEnd.antt)
   equates the self-optimized compiler's function table plus main with
   the table supplied to the backend at every index. `kernel` identifies
   the six source functions and proves denotation equality for every
   generic argument list, value argument list and result type.
2. **Recursive evaluation.** The generated `Certificate.linked` uses
   [StageRulesAt](src/StageRulesAt.antt) to expose each function's next
   effect at any supported arena location. [Trace](native/packed/Trace.antt)
   checks every actual memory index against 16. Forgetting the tighter
   bounds produces a derivation for [StageRefine.refine](src/StageRefine.antt),
   the general tree semantics theorem. Fuel and depth affect only the
   search for this finite derivation.
3. **Loading and bytes.** [Loader](native/packed/Loader.antt) checks
   the entire 16-by-8 initializer against Rattle's layout encoder and
   preserves the first block while the loader appends Linux input statics.
   [Memory](native/packed/Memory.antt) proves that each bounded load
   decodes the intended word and each store preserves the other words
   and remaining blocks. The proof uses the loader's alignment and
   address-space constraints. It assumes no fixed base address.
4. **Machine safety.** [Follow](native/packed/Follow.antt) lifts a
   bounded derivation through calls and continuations. It passes
   updated bytes and access history to the caller.
   [Wrapper](native/packed/Wrapper.antt) handles the static pointer,
   actual result load and return. [Safety](native/packed/Safety.antt)
   preserves the invariant across every machine step.
   [Launch](native/packed/Launch.antt) discharges source safety for
   arbitrary permitted Linux argument and environment strings.
5. **Machine code.** [Runs](native/Runs.antt) applies the verified
   backend theorem to the literal ELF. [Exit](native/Exit.antt) uses
   the explaining MIR execution of each reachable native snapshot.
   [Observed](native/packed/Observed.antt) combines that conclusion
   with the tree representation proof.

The build had 12 certified pieces, 32,768 matching bytes and no
overflow stubs. The build driver discovers the offsets from the survey.
In this build it rejected a flipped bit at 22,480 in function 1 and
another at 28,768 in the arena's program word. Neither corrupted file
is executed.

## Boundaries and next step

The evaluator retains its 16-bit handles. This wrapper supplies a
closed input that fits exactly in 16 words. An arbitrary program could
outgrow the static before reaching the evaluator's 65,536-word limit.
The bounded derivation is essential. Linux arguments never select a
different program here.

The [kernel driver](native/recheck.py) requires empty axiom lists for
the source, generated table, call coverage and observed result, including
their dependencies. Both kernels checked 124,638 items in the tested
build. The observed-result theorem depended on 70,326 other items.
The library check permits the two upstream classical
axioms in unrelated declarations. Both kernels use the standard native
extensions for naturals, characters and strings. Parsing the textual
Words source, file I/O, comparing bytes on disk and the physical Linux
host remain outside the proof. The formal endpoints are the reified
source and the literal image under Rattle's machine model.

The next target is to infer a sufficient arena bound for a sequence of
calls, prove that each call receives the previous one's memory, and run
the [projection chain](PROJECTIONS.md) under a single native entry point.
The self-optimized compiler equality here concerns the construction of
the executable. The native workload is the one recursive example above.
