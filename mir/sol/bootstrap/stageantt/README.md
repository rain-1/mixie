# Staging AnTT's existing evaluator

Can Mixie reuse the AnTT compiler? This experiment stages one part of the
Rust fast kernel and produces four standalone native programs. The most useful
example is [the byte writer from InstrTable](../instrtable/src/Bytes.antt).
Its original module and dependencies remain separate throughout.

## Try it

Use the [sibling Rattle checkout](../../../WORKFLOW.md), pinned here at
`3237c1496bb7566637d2bacf51c67d8c984d4e56`, Python 3.10 or later and
the Rust toolchain from its `antt/rust-toolchain.toml`. Start in the Mixie
root. `make -C mir tools` builds the two stock binaries and populates the
Cargo cache if needed. The experiment itself builds offline. Choose a
fresh directory for each run. Both Make targets use the same directory.

```sh
export STAGE_ANTT_WORK="$PWD/out/stageantt"
make -C mir source-stage-antt
printf '4 16909060\n2 16909060\n' | "$STAGE_ANTT_WORK/suite/byte-native"
printf '500 123\n' | "$STAGE_ANTT_WORK/suite/first-native"
printf '600 55\n' | "$STAGE_ANTT_WORK/suite/second-native"
printf '100 987\n' | "$STAGE_ANTT_WORK/third/program-native"
make -C mir bench-stage-antt
```

The byte program prints `04030201` and `0403`. It accepts a width up to
4,096 and a small natural, and prints two hex digits per byte, low byte
first. Width zero gives an empty line. The numeric programs take a count
up to 1,000,000 and a seed. They print the resulting decimal natural.
Small naturals range from 0 to 2⁶³ − 1. The programs print `fallback` on
bad inputs, excessive work or a wide intermediate. The caller must handle
that result. No executable can authorize a proof.

### Supply another numeric definition

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
dir=mir/sol/bootstrap/stageantt
python3 -B "$dir/run.py" --program "$dir/Third.antt" out/my-loop
printf '5 42\n0 123\n' | out/my-loop/program-native
```

Use a trusted, self-contained file like [Third.antt](Third.antt) defining
`walk : ℕ → ℕ → ℕ`. The base case returns the seed. The recursive call
decrements the counter and transforms the seed by a short chain of
`+`, `*`, `-`, `/` or `%` with small right-hand constants. The driver
asks stock `antt nf` for one sample, then traces the check of that
equation. The compiled bytecode must expose a unique supported chain.
An unsupported shape, an ambiguous constant, a failed proof or a
fallback on the required comparison inputs stops generation. The driver
adds the path type `check`, the proofs and trial declarations itself.
Use fresh names for any helpers.

## What gets specialized

1. [plan.py](plan.py) checks the source digests of the fast judge's
   `code.rs`, `run.rs` and `native.rs`. It projects the explicit arms of
   `Machine::steps` into a small B1 switch. A static opcode and expected
   instruction header select among 27 handler calls. The observed header
   is a dynamic input. Unsupported arms remain in the original dispatcher.
2. Before any profiling, the [frozen Rattle generator](../futamura/)
   specializes that switch. The existing MIR graph runner executes the
   generator and the resulting compiler. The [trace probe](trace.rs)
   records instruction locations, headers, native operand words and
   tagged small constants. It never writes out a frame or heap value.
   The host selects up to 32 hot headers in chains of at most 12.
3. For each header the frozen compiler generates a residual packet.
   [The checked packet path](../checked5/) binds the exact input and
   output and checks the B1 specialization laws in both stock kernels.
   The host follows the residual jumps to recover the selected Rust
   expression. Compile-time assertions check the Rust opcode constants.
4. One scratch build of `antt-core` runs the guarded chains. Each step
   uses the original Rust handler, live frame, operand pool, continuation
   and fuel charge. When a successor differs, execution resumes from the
   current program counter. Completed effects stay committed. A second
   build logs these steps for comparison with a traced stock build.
5. [residual.py](residual.py) recognizes two recurrence shapes in the
   selected handlers. It generates an AnTT recurrence and a proof by
   induction for arbitrary inputs. The [byte proof](ByteLaw.antt.in)
   imports the actual `InstrTable.Bytes.to-le`. The runtime loop uses
   the existing judge's `native::short_answer` through a temporary
   re-export in a disposable copy. The resulting binaries accept new
   arguments without loading AnTT or replaying a trace.

## Evidence and limits

The packet proofs cover the B1 dispatch model. The induction proofs
cover equality of the source and reconstructed AnTT functions. Each
named proof is audited for zero axioms. The stock kernels run with the
trusted native `nat` extension enabled. The Rust-to-B1 projection, host
pattern recognition, Rust emission and machine code remain outside those
theorems. This is a bounded staging experiment. General Rust lowering,
arbitrary AnTT evaluation and native compiler correctness remain open.

The suite compares every recorded instruction and the final output,
diagnostics and exit code of four checker builds. It includes a fresh
operation order, a wide natural, cold execution, an incorrect equation
and a step limit inside the hot loop. Separate controls corrupt the
header, make the guard tautological, redirect a jump, supply an unknown
opcode and change the recovered operands. Both stock kernels independently
check each native answer against the original source. The byte tests
compare whole lists, including padding and truncation.

The scratch directory retains the packet files, generated proof sources,
audit logs, generated Rust and executables. The experiment leaves the
installed kernels and upstream sources untouched. No benchmark or test
uses the reserved verifier holdout.

## Results from the pinned build

The [main run](results/suite.json) and [separate compilation](results/third.json)
produced the same 7,374-word dispatch compiler. Both stock kernels checked
135 named claims in the first dispatch package and 51 in each of the
other two packages. These counts include shared lemmas. They also
audited the four induction proofs and checked 24 native answers per
definition. [Independent tests](test_native.py) compared each binary
with 1,066 more reference results, including the last safe seed, the
first overflowing seed, the work cap and the first value above it.

| Program | Recovered operation on the current value | Example input | Output |
| --- | --- | --- | --- |
| [First](Train.antt) | Multiply by 17, add 3, reduce modulo 65521 | `500 123` | `48418` |
| [Second](Second.antt) | Add 91, multiply by 19, reduce modulo 4099 | `600 55` | `1287` |
| [Third](Third.antt) | Multiply by 7, divide by 3, reduce modulo 101 | `100 987` | `50` |
| [Byte writer](../instrtable/src/Bytes.antt) | Emit the remainder modulo 256, continue with the quotient | `4 16909060` | `04030201` |

The first checker variant used 21 distinct headers. On a fresh numeric
input, guarded handlers executed 13,872 of 17,305 recorded steps. On the
fresh module input, they executed 3,786 of 30,081. That replay includes
the client and its dependencies, 38 modules in total. The cold check took
zero guarded steps. The false equation and step limit failed at the same
places as stock, after 6,072 and 2,063 guarded steps respectively. All
nine pairs of recorded instruction traces agreed.

### Timing the checker

[bench.py](bench.py) times complete single-worker checks with process
startup on one Linux CPU. Each run compares stock with stock and stock
with the uninstrumented candidate in 16 pairs each, alternating order.
The numeric input checks eight 50,000-step walks. The package input checks
a 1,024-byte round trip through `to-le` and `value-le` with their
dependencies. Both inputs are checked by both stock kernels before timing.
The machine used an Intel Core i5-9400F, Rust nightly 2026-08-15, release
builds with LTO off, 16 codegen units and `-Clinker-features=-lld`.

| Workload | Median time change [run 1](results/timing.json) | [Run 2](results/repeat.json) | Candidate faster |
| --- | ---: | ---: | ---: |
| Arithmetic | −1.89% | −1.61% | 31 of 32 pairs |
| 38 modules | −0.22% | −0.43% | 25 of 32 pairs |

Each change uses the median of the paired candidate/stock ratios. Median
absolute stock/stock gaps on the module workload were 0.66% and 0.32%.
The guard chains helped this arithmetic test, but the module effect is
small relative to that variation. Generation, proof checking of the
specialization and Rust builds cost extra. These numbers measure neither
a net build saving nor the speed of the extracted executables.

Keep the candidate out of normal checking. A useful next test would
profile repeated reductions in a large existing proof, select one stable
definition and measure whether reusing its compiled body across clients
can pay for generation and independent checking. Count misses and rebuilds
after a dependency changes.

To repeat timings with the same binaries and new input directories, run

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
python3 -B mir/sol/bootstrap/stageantt/bench.py \
    "$STAGE_ANTT_WORK/suite" "$STAGE_ANTT_WORK/repeat"
```
