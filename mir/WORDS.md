# Words, a native compiler from a staged interpreter

Words is a small language for unsigned integer and array programs. The
[interpreter](src/Words.antt) defines its 16 opcode handlers once using
Rattle MIR. Specializing the interpreter at a static program removes
opcode dispatch. The resulting MIR retains dynamic loops, tests, memory
operations and recursive calls. Each compiled program comes with a proof
of that transformation for arbitrary inputs.

## Try it

Follow the [checkout and tools setup](README.md#reproduce). The native
path uses x86-64 Linux, GCC, GNU binutils and Python 3.10 or later. These
commands run from the Mixie root.

```sh
make -C mir tools
make -C mir words
out/mvp/factorial/compiled 10 0
out/mvp/factorial/interpreted 10 0
cat out/mvp/factorial/compiled.s
```

Both programs print `3628800`. The two arguments supply the initial
words. Any additional arguments initialize up to 256 memory cells in
order. Unspecified cells start at zero.

```sh
make -C mir words SOURCE=mvp/examples/sum.word
out/mvp/sum/compiled 4 0 10 20 30 40
make -C mir words SOURCE=mvp/boundary.word
out/mvp/boundary/compiled 41 65
```

These print `100` and `21`. Supply an absolute path for a file outside
the `mir` directory. Generated files live under `out/mvp/<source stem>/`.
The compiler replaces the published `compiled` executable after both
AnTT kernels accept the named proofs. An unsuccessful rebuild can leave
an earlier executable there. Check the build exit code.

## Write a program

The [factorial source](mvp/examples/factorial.word) is a complete example.

```python
def main(n, unused):
    acc = 1
    while n > 1:
        acc = acc * n
        n = n - 1
    return acc
```

The [reader](mvp/frontend.py) uses Python's syntax parser. It never
evaluates the input as Python. Words has its own rules.

* Define `main` and optionally other functions. Each takes two words and
  ends with an explicit return. Calls may be recursive. All calls share
  the same memory and have private locals.
* Use a variable or a literal from 0 through 2⁶⁴−1 as an operand.
  Assign before use. Each function can have 59 additional named locals.
  Write one operation per assignment. For example, assign `t = n - 1`
  before `r = main(t, 0)`.
* Addition, subtraction and multiplication wrap modulo 2⁶⁴. Use `%`
  for remainder, which returns zero for a zero divisor. Use `&`, `^`
  and `>>` for bit operations. Shift counts are reduced modulo 64.
* Use `if`, `elif`, `else`, `while` and `break`. Conditions compare two
  operands with `<`, `<=`, `>`, `>=`, `==` or `!=`.
* Read with `x = mem[i]` and write with `mem[i] = x`. Addresses wrap
  modulo 256. The executable prints the returned word. The benchmark
  also compares every cell in the final array.

## How the interpreter becomes native code

1. The reader produces structured instructions. The interpreter already
   knows the program's static shape, operand descriptors and callee IDs.
   It emits a Rattle `switch` over the handler table for each opcode.
   A loop emits one copy of its body and a call retains its target.
   This staging discipline keeps specialization finite even for recursion.
2. [Dispatch](src/Dispatch.antt) proves how to select an arm for a known
   byte. [Drive.frozen](src/Drive.antt) eliminates that switch, preserving
   the complete denotation including the continuation. This rule works
   for any such Rattle MIR switch with a literal in 0 through 15.
   Other switches retain their dispatch. The specializer contains no
   benchmark-specific cases.
3. [The build](mvp/compile.py) runs the [self-applicable compiler
   generator](STAGING.md) and normalizes the generated compiler's output.
   A general theorem equates that output to the pass in step 2. [The backend](mvp/backend.py) parses the normal form and
   serializes the same parsed trees back into the proof. The certificate
   in `src/Lib.antt` under the output directory checks the exact function
   list by reduction. The backend refuses any residual switch.
4. `correct` uses [Words.outcomes](src/Words.antt) and the existing
   [machine simulation](src/Simulation.antt). For every invocation,
   outcome and event sequence, the source MIR can finish with that
   observation exactly when the residual MIR can. `eliminated` checks
   that no opcode switch remains anywhere in the output bodies. Both
   kernels must find these declarations in a fresh proof cache.
5. The backend renders this MIR subset as C and GCC produces
   `compiled.s` and the executable. The comparison VM takes the same
   AnTT opcode handlers with dynamic operands, and executes a flattened
   instruction array. Its code and the program data are compiled
   separately without link-time optimization.

**Proof boundary.** The proof starts at the structured interpreter's
Rattle MIR and ends at the checked residual MIR. The source reader,
choice of staging, runtime comparison VM, C renderer, GCC and linker
are outside this theorem. The bytecode interpreter benchmark reads
another program from mutable memory. Its dynamic opcode tests must
remain. Only the outer Words dispatch can disappear. The native
measurements do not establish termination, stack safety or a verified
x86 backend. The compiler generator runs in the structural tree language.

A separate [native proof](NATIVE.md) takes a closed Words kernel from
the self-optimized path through RattleMini and proves the normal exit
code of the exact Linux x86-64 image.

## Reproduce the measurements

```sh
# Full demonstration including the existing checker. Requires rustc-dev.
make -C mir mvp

# Just the new compiler and its tests
make -C mir words-bench

# Just the existing proof checker, including a direct rebuild
make -C mir checker-bench
```

See [the direct build setup](DIRECT.md#reproduce) for the pinned Rust
toolchain. The [checker measurement](mvp/checker.py) rechecks one fresh
cache with the stock and specialized proved kernels, using a single
worker and the same native extensions. It warms each once, alternates
order across four pairs and reports the ratio of medians. Wall time
includes process startup and reading the cache. Build time is excluded.
`out/mvp/checker.json` records the raw times and binary digests.

[The suite](mvp/bench.py) checks seven programs and a
[multi-function boundary case](mvp/boundary.word). A wrong factorial
operation must fail at the exact residual equality. The
[bounded probe](mvp/Probe.antt) evaluates small examples with Rattle's
own execution trees and byte memory. Its bound is independent of the
preservation proof.

[The timing harness](mvp/benchmark.c) checks 512 deterministic cases
per workload against [handwritten C](mvp/reference.c). It compares
the result and all 256 memory words on each path. Timed runs use
64 inputs per batch, one warmup, seven rotating rounds and at least
12 ms per path per round. Results are median nanoseconds per call.
Input construction and restoring arrays for sort are outside the timer.
All paths use GCC at `-O3 -march=x86-64 -fno-lto`. Text sizes sum the
object's `.text*` sections, excluding the runner and program data.

`out/mvp/bench.json` records samples, sizes, specialization time,
certificate checking time, native build time and the joint independent
kernel recheck time. Dependencies are warmed once for the suite.

## Example run

On an Intel Core i7-1185G7 with GCC 14.2.0 on Linux, both stock kernels
checked the eight generated certificates. All 3,584 native cases agreed
on output and final memory. The extra boundary case covers shared writes
through a call, wraparound and the zero divisor rule.

| Program | VM ns | Native ns | C ns | VM speedup | Native / C time | Native text bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Inner bytecode VM | 2,343.7 | 225.0 | 112.7 | 10.42× | 2.00× | 126 |
| Factorial | 120.6 | 6.0 | 7.9 | 20.04× | 0.76× | 98 |
| Recursive Fibonacci | 18,234.6 | 801.0 | 816.0 | 22.77× | 0.98× | 983 |
| Euclidean GCD | 380.6 | 237.7 | 236.8 | 1.60× | 1.00× | 47 |
| Integer power | 1,158.8 | 61.1 | 70.8 | 18.96× | 0.86× | 73 |
| Insertion sort | 10,031.6 | 699.2 | 685.3 | 14.35× | 1.02× | 117 |
| Array sum | 1,645.3 | 113.9 | 110.9 | 14.45× | 1.03× | 36 |

The median of the seven VM speedup ratios was 14.45×.
6 of 7 met the 3× target and 7 of 7 took at most twice the handwritten
C time. The GCD inner loop still needs an unsigned division. The inner
bytecode VM still reads dynamic instructions and masks its memory indices.
Individual ratios vary between runs.

Median specialization took 0.240 s per program after loading dependencies.
Checking a certificate took a median 0.240 s. The separate two-kernel
recheck of the suite took 1.56 s.

The existing AnTT checker took 11.414 s stock and 11.647 s specialized
on 12,986 items, giving 0.980×. The repeated checker runs have yet to
establish a reliable speedup from specializing the evaluator's mode.
