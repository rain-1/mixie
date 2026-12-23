# Eleven verified, naïve Rattle MIR programs

Each link in the first column opens a complete recursive function table.
Each program calls itself at slot 0. No memo table, rolling state or
specialization is involved. Start with [Paths](paths.mir) for a small
example, or [Decode Digits](decode-digits.mir) to see memory reads.

I selected these problems from the [220-program Mixie scorecard](../../challenges/tiers/SCORES.md).
The last column divides original by generated work at the shared input
size in the [Scheme baseline](../../challenges/tiers/baseline.scm).
These figures measure the original guest machine's work. For the new
MIR results and the verified transformation, see [Rolling dynamic
programming](DP.md) and run `make -C mir ten-dp`.

| Rattle MIR | Tier | Task | Proved shared answer | Scheme work ratio |
|---|---|---|---:|---:|
| [Nonadjacent](nonadjacent.mir) | Medium | Maximize loot with no adjacent houses | 8 | 115.2× |
| [Stair Cost](stair-cost.mir) | Easy | Pay at the first stair, then minimize fees with jumps of one or two | 8 | 115.2× |
| [Paths](paths.mir) | Medium | Count horizontal and vertical lattice paths | 12,870 | 81.2× |
| [Bandwidth Blocks](bandwidth-blocks.mir) | Medium | Cover the sequence with singles and pairs at minimum cost | 69 | 30.1× |
| [Broken Bridge](broken-bridge.mir) | Easy | Count ways to jump one or two squares without landing on a hole | 1,597 | 74.9× |
| [Delannoy](delannoy.mir) | Medium | Count lattice paths when a diagonal step is also allowed | 8,989 | 68.5× |
| [Tilings With Holes](tilings-with-holes.mir) | Easy | Tile the free squares with singles and dominoes | 987 | 62.5× |
| [Decode Digits](decode-digits.mir) | Medium | Count readings as letters numbered 1 through 26 | 987 | 48.7× |
| [Pair or Pay](pair-or-pay.mir) | Medium | Minimize the cost of singles at face value and pairs at absolute difference | 7 | 46.2× |
| [Take Ends of Pair](take-ends-of-pair.mir) | Medium | Maximize the sum of products of disjoint adjacent pairs | 23,254 | 40.3× |
| [Segment Products](segment-products.mir) | Medium | Maximize the product of block sums for blocks of length one or two | 130,767,436,800 | 29.4× |

The names, tiers and boundary conditions follow the local exercises.
For example, the [original Stair Cost](../../challenges/min-stairs.scm)
always starts at index zero. Paths takes the two numbers of steps
remaining. Its shared input is (8, 8), so it counts paths on a grid of
9 by 9 vertices.

## Challenge 11 · Bandwidth Blocks

[The original problem](../../challenges/arena/schedules.scm#L8) bills a
single at its price and a pair at its larger price plus two. On [4,9,9],
pairing the first two costs 11 + 9 = 20. Taking the first alone and
pairing the final two costs 4 + 11 = 15. Three singles cost 22.

[The specification](../src/TenChoices.antt) constructs the set of costs
of complete coverings. It uses the first price plus any excess of the
second for the peak. The lemma `peak` proves that this agrees with the
machine's comparison. The conclusion `Least (plans xs) v` supplies a
legal covering with cost v and proves that every covering costs at least v.

[The recursive input](bandwidth-blocks.mir) calls both suffixes. The
[optimized theorem](../src/DPTen.antt) transfers the same minimum and
memory guarantee to the reverse scan. Both require a valid slice and
`Fits bandwidth xs`, which bounds both candidates at every suffix.
A losing pair can still overflow. The generated examples reject
[2⁶⁴ − 2, 0] for that reason. The native tests try [2⁶⁴ − 3, 0] in
both orders, with a pair cost exactly equal to the largest u64.

Run `make -C mir ten-dp CASE=bandwidth-blocks`. The output is in
`out/ten-dp/single/bandwidth-blocks/bandwidth-blocks/optimized.mir`.
The historical `ten` command names remain valid for the expanded suite.

## What is proved

[Ten.antt](../src/Ten.antt) exports one theorem per program under its
benchmark name. Each concludes a [Checked](../src/FrameOps.antt)
contract for the actual MIR table, including a bounded successful Rattle
machine execution, an invariant for reachable states, and a unique
result and final memory for every successful replay. All eleven programs
leave the whole arena unchanged.

* **Optimization tasks.** [TenChoices](../src/TenChoices.antt) defines
  which scores legal decisions can attain. The maximum or minimum must
  be attainable, and every legal competitor must be no better. For
  Nonadjacent, skipping the first house leaves the tail available.
  Taking it adds its value and excludes the next house. The proof
  constructs a witness for the winning choice and bounds both groups.
* **Counting tasks.** [TenRoutes](../src/TenRoutes.antt) enumerates
  jump sequences, tilings and letter sequences. [TenGrid](../src/TenGrid.antt)
  enumerates move strings. The computed number must equal the length of
  the corresponding enumeration. For example, 226 admits [2,2,6],
  [2,26] and [22,6]. A leading zero cannot start a letter.
* **Execution.** [TenMIR](../src/TenMIR.antt) builds nine distinct MIR
  tables from a common recursion pattern. [TenRun](../src/TenRun.antt)
  proves both recursive calls, the memory reads and the return.
  [TenScore](../src/TenScore.antt) proves the branches and arithmetic.
  [TenGrid](../src/TenGrid.antt) implements and proves the two grid
  programs. [TenInputs](../src/TenInputs.antt) separately proves that
  Mixie's MIR frontend accepts and reconstructs every table exactly.
* **Concrete results.** [TenExamples](../src/TenExamples.antt) proves
  all eleven answers in the table at the original comparison inputs.
  The shared inputs for the product tasks include values above nine.

## Inputs and arithmetic

Every entry takes an arena pointer and two u64 arguments. For arrays,
these are the starting word offset and number of elements. The input
slice must fit in the 65,536-word arena. One denotes a blocked square.
An empty decoding or tiling has one valid solution. The naïve array
implementations evaluate both suffixes before choosing a result, even
when a guard can discard one. This can do more work than the original
Scheme's short-circuit branches.

The array contracts use nonnegative words. Signed variants of original
Scheme tests, including negative fees and weights, are outside this
suite. [TenBounds](../src/TenBounds.antt) discharges all arithmetic
bounds for arrays of up to 19 values in 0–9. The general contracts
accept other fitting inputs using [TenSpec.Fits](../src/TenSpec.antt).
Decode Digits requires decimal input. [TenFits](../src/TenFits.antt)
checks the arithmetic precondition for concrete inputs, including
intermediate products and losing alternatives. The check runs on the
proof side. The programs themselves use wrapping u64 instructions.

For grids, the two arguments are horizontal and vertical distances.
The public theorems cover a sum of distances up to 40. The general
grid theorem also accepts larger u64 distances when the count fits.
The programs are deliberately exponential. A proof of a successful
path does not promise a practical run time or sufficient native stack.

## Run the checks

From the repository root with the [pinned Rattle tools](../README.md#reproduce),
Python 3.10+, GCC and Chez Scheme installed, run

```sh
make -C mir ten
```

For one challenge, use the name of its MIR file without the extension.
Omit `CASE` to run the same command for the whole suite.

```sh
make -C mir ten-check CASE=paths
make -C mir ten CASE=paths
make -C mir ten-dp CASE=paths
```

The first command checks the input and installation proof with a local
cache. The second verifies and tests the recursive baseline. The third
derives the optimized table, verifies it and compares its result and work.
Single runs read only the selected MIR file. The imported AnTT modules
and shared fixture checks still cover common dependencies.

The two full verification modes write `report.json` in `out/ten/` or
`out/ten-dp/`. Single runs use `single/<name>/` inside those directories,
so a run for Paths leaves the suite report intact. A new run marks its
report incomplete until all checks pass.

| Report field | Evidence |
|---|---|
| `both_kernels_no_axioms` | Named conclusions replayed by both kernels with no axioms in their dependency reports. The native nat, char and string extensions are enabled. |
| `observed` | Shared arguments, result and native comparison counts. DP runs add stress cases and interpreter counts of MIR statements and calls. |
| `elapsed_seconds` | Wall time for the verification and comparison pipelines, including setup and test overhead. These times do not measure the speed of a compiled function. |

The [driver](../mvp/ten.py) checks equality of each .mir file and the
printed table against the proved definition. The suite tests that changing
the decoding limit from 26 to 27 fails the equality proof. Single runs
change a constant in the selected input and, for DP, its output. Both kernels
recheck the complete certificates and the driver checks the named
theorem dependencies for axioms.

The separate native test builds shared libraries under
`out/ten/<name>/mixie.so` and compares them with the
[original Scheme definitions](reference.ss) on 14,292 cases. Those
include empty arrays, ties, zeros, nonzero offsets, slices at the end
of the arena, grids with a zero dimension and all eleven shared inputs.
The formal guarantee ends at MIR. The comparison tests the GCC builds
and the correspondence with the historical Scheme implementations.

## Change a shared example

Edit [the manifest](../mvp/ten_cases.py). Each key connects a MIR file
to the matching declarations in TenInputs, Ten, DPTen and TenExamples.
The entry specifies its task, shared input, expected answer, comparison
cases and historical Scheme source. Then run

```sh
make -C mir ten-examples
make -C mir ten-check
```

Review the changed lines in [TenExamples](../src/TenExamples.antt).
The generator replaces only the marked region. Normal runs reject stale
examples. AnTT checks each stated answer against the formal definitions.
Chez receives the source locations, calling conventions and test inputs
and evaluates the original functions without access to the expected answers.
New challenges still require an independent specification, an executable
MIR input and proofs for the original and optimized contracts.
