# One loop, two verified bit counters

**Mixie optimizes its own Rattle MIR, then specializes a bit counter into
two programs. Both Rattle kernels check the answer for every 64-bit input.**

The [input](mvp/abstract/bitcount.word) counts occurrences of a selected
digit in exactly 64 bits. For example, 13 is `1101` with 60 leading zeros.
It has three ones and 61 zeros.

## Run it

With the [pinned Rattle tools](README.md#reproduce), GCC and Python 3.10+
on x86-64 Linux, run these commands from the repository root.

```sh
make -C mir bitcount
python3 -B mir/mvp/bitcount.py --run 13 0xdeadbeef 0xffffffffffffffff
```

The first command builds the self-optimized analyzer, generates all
three MIR tables, checks the proofs and runs the native examples.
Allow a few minutes. The second command reuses those builds.

| Input | Ones | Zeros |
|---|---:|---:|
| `0` | 0 | 64 |
| `13` | 3 | 61 |
| `0xdeadbeef` | 24 | 40 |
| `0x8000000000000000` | 1 | 63 |
| `0xffffffffffffffff` | 64 | 0 |

## What changes

The driver reads one program and supplies three versions of its first
assignment. The loop is identical in all three inputs. Mixie sees
`mode = y` for the runtime version, `mode = 1` for the ones counter and
`mode = 0` for the zeros counter. The input word `x` always stays dynamic.

Here is the part of the loop where the generated programs differ, with
local names restored.

```text
Runtime selector          Fixed to one              Fixed to zero
bit = x & 1               bit = x & 1               bit = x & 1
flag = (mode == 0)        flag = (mode == 0)        flag = (mode == 0)
if flag:                                            bit = bit ^ 1
    bit = bit ^ 1
count = count + bit       count = count + bit       count = count + bit
```

Each version then shifts `x` right and decrements the remaining bit count.
The analyzer tries the loop twice. The first back edge loses the initial
facts about the counter and remaining iterations. The fixed mode survives
the join, so the second trial can remove the conditional on every
iteration. The comparison still writes its scratch local. All versions
have the same loop guard and perform 64 iterations.

[BitDemo.shape](mvp/abstract/BitDemo.antt) checks that the optimizer
itself goes from 51 to 50 packed branches. It also checks that the
generic client stays identical and both specialized clients go from
one packed branch to zero. This measure counts explicit conditionals.
Loop guards have a separate representation. No speedup is assumed.

## What the proof says

For every input word `x`, every value `y` in the old selector slot and
every valid starting arena, [BitDemo.specialization](mvp/abstract/BitDemo.antt)
proves all four results together.

```text
generic(x, 1) = ones(x, y)  = pop(64, x)
generic(x, 0) = zeros(x, y) = 64 − pop(64, x)

pop(0, x)     = 0
pop(n + 1, x) = (x mod 2) + pop(n, floor(x / 2))
```

The specialized functions retain the two-word calling convention. The
answer is independent of the unused argument. For each call the proof
constructs a returning Rattle execution and establishes that every
returning replay gives that answer with the original memory unchanged.

1. [BitCount.run](src/BitCount.antt) proves the source loop by induction
   on the remaining bits. The accumulator plus the remaining count is
   at most 64, so the wrapping arithmetic stays exact.
2. [Generations.verified](mvp/abstract/Generations.antt) supplies the
   importer and optimizer executions for the self-optimized table.
   [LawPipeline.generated](src/LawPipeline.antt) transports executions
   to the program parsed from the optimizer's returned memory.
3. [BitResult.from-memory](src/BitResult.antt) transfers the source
   proof to those bytes. `exported` connects it to the installed table.
   The kernels also check the emitted MIR records against each table.

The proof starts at the reified Rattle MIR. The driver checks the
translation of this particular input against that MIR by equality.
The general Python parser, code renderer, GCC and CPU are outside the
proof. The native cross-check compares all programs with Python's
`int.bit_count()` on edge cases, single-bit patterns and seeded random
inputs. The all-input guarantee comes from the MIR proof.

## Inspect the artifacts

Under `out/bitcount/` the driver writes the following files.

| File | Contents |
|---|---|
| `result.txt` | Loop bodies side by side and sample results after successful verification |
| `generic/optimized.mir` | Runtime-selector control program |
| `ones/optimized.mir`, `zeros/optimized.mir` | Two installed MIR tables |
| `execution/src/BitDemo.antt` | Proof against the generated modules |
| `{generic,ones,zeros}/compiled.c` and `mixie.so` | C renderings and native builds used by the runner |
