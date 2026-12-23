# LeetCode 70 · Climbing Stairs

Mixie converts a recursive function into a loop. The original repeatedly
solves the same subproblems. The loop computes each pair of adjacent
answers once and keeps two words of state plus a temporary. The input
height stays dynamic.

At 45 stairs both programs return **1,836,311,903**. The verified returning
paths take **11,017,871,416** and **49** Rattle machine transitions.

For the self-applicable optimizer that runs both passes through one MIR
entry point, see [the combined demonstration](COMBINED.md).

## Reproduce the separate passes

With the [pinned Rattle tools](README.md#reproduce), Python 3.10+ and GCC
on x86-64 Linux, run this from the repository root.

```sh
make -C mir stairs
```

The driver builds the importer and self-optimized analyzer, runs the
analyzer on the [recursive input](mvp/abstract/stairs.word), transforms
the returned program, and checks the exported MIR with both kernels.
It requires every named proof dependency closure to be axiom-free.
Inspect these files under `out/stairs/` after success.

| File | Contents |
|---|---|
| `client/optimized.mir` | Recursive MIR after the existing branch pass |
| `pattern/optimized.mir` | Rebuilt executable recurrence optimizer |
| `rolling.mir` | Function table emitted by the recurrence pass |
| `execution/src/StairDemo.antt` | Proof tying the analyzed input, returned bytes and exported table together |
| `client/compiled.c`, `compiled.c` | Native test renderings before and after the rewrite |
| `result.txt` | Counts from the checked formulas and native test summary |

## How the executable rewrite works

The self-optimized 13-function analyzer leaves both dynamic branches in
the [Words input](mvp/abstract/stairs.word) in place. It also processes
the [recurrence pass](src/PatternMIR.antt) as a client. The resulting MIR
function takes the analyzer's return cursor and the same memory block.
Its second word argument is unused.

Here are the first four statements of `pattern/optimized.mir`, with the
enclosing `seq` nodes omitted. Local 1 holds the cursor. Local 0 points
to the block. The comparison rejects an unexpected length before any
loads. The next two statements fetch the high field of the first seed.

```text
(assign 3 (binary ne (int u64) (copy 1) (constant (int u64) 65444)))
(cond (copy 3) (seq (return (copy 1)) skip) skip)
(assign 4 (binary bit_and (int u64) (constant (int u64) 65519) (constant (int u64) 65535)))
(assign 5 (load (further (deref (copy 0) (int u64)) (copy 4))))
```

Packed images end at word 65,536. The new function handles three cases.

| Input | Effect | Return cursor |
|---|---|---|
| Length differs from 92 words | Preserve the entire arena | Original |
| Invalid seed field or any mismatch | Preserve the entire arena | Original |
| Exact recurrence match | Overwrite the last 75 words with the loop | 65,461 |

[Pattern](src/Pattern.antt) derives both templates by encoding the
reference functions with distinct 32-bit seed halves 100 through 103.
The codec adds eight to each numeric field. Replacing the four markers
108 through 111 with variables gives a template. The layout theorem
checks that filling the variables reproduces each ordinary encoding for
**every** pair of seeds. The executable checks each captured field is in
the interval `[8, 2^32 + 8)`. The fixed words cover the whole module,
including all operands, selectors, calls and register assignments.

| Seed | Input cells | Saved locals | Output cells |
|---|---|---|---|
| Height 0 | 65519, 65520 | 5, 6 | 65526, 65527 |
| Height 1 | 65500, 65501 | 7, 8 | 65516, 65517 |

The output overlaps the input. [The read proof](src/PatternRead.antt)
establishes that all fields are checked before any write.
[The write proof](src/PatternWrite.antt) relates each store to the
original captured value even after its input cell has been overwritten.
The pass needs no second buffer.

The [reference pass](src/StairPass.antt) remains the specification.
[PatternResult.execute](src/PatternResult.antt) constructs a returning
machine path for every codec-supported module stored in the producer's
output region. The result bytes encode exactly the reference output.
A miss preserves the whole arena. A hit preserves everything outside
the output. [PatternChain](src/PatternChain.antt) composes that result
with any verified producer returning an admitted module, proves strict
decoding succeeds again and transfers the execution and cost comparison
to the program read back from memory.

### Self-application and its limits

Mixie imports the recurrence pass from 3,135 MIR event words and returns
the same 3,533 packed program words after optimization. The rebuilt pass
then runs on that image. Its length guard returns immediately, preserving
the entire block. On the 92-word client it emits a different program.
The seed values and input height are dynamic. The supported recurrence
shape and register layout are fixed.

In this standalone demonstration the Python driver sequences the two
calls and the proof composes their executions at the shared memory
boundary. [The combined optimizer](COMBINED.md) now performs that
sequence in MIR. General recurrence discovery remains open.

## What is proved

1. **The problem specification.** [Climbs](src/Climbs.antt) represents
   ordered sequences of one- and two-stair moves indexed by their total
   height. Ranking is injective, stays below `ways(n)` and covers every
   index from zero through `ways(n) - 1`. Thus the recurrence counts exactly
   the desired sequences, including the empty climb at height zero.
2. **The transformation.** [StairResult.correct](src/StairResult.antt)
   applies to every match, every pair of 64-bit arguments and arbitrary
   bytes in the single starting memory block. Both functions have a
   returning machine path. Every successful replay returns the same
   word and leaves the block unchanged. Both use wrapping addition.
   [StairSpec.exact](src/StairSpec.antt) proves agreement with natural
   numbers for seeds 1 and 1 throughout heights 0 through 45.
3. **The code that ran.** [StairDemo](mvp/abstract/StairDemo.antt)
   recovers the pass from the analyzer's successful execution, applies
   it to the analyzer's client output and decodes the resulting program.
   The driver supplies the words from native execution as a candidate.
   The kernels check those words, the exported MIR and the final
   comparison against the raw client. The driver also mutates each
   fixed word, tries malformed seed halves and cursors, and checks
   Fibonacci and full-width seed substitutions.
4. **The work.** [StairRun](src/StairRun.antt) follows both recursive
   children. For the loop it tracks adjacent terms at indices `i` and
   `i + 1` with `n` iterations left. The result remains the term at
   `i + n`. The caller list stays within `n + 1` slots for the source and
   one for the loop, including the initial caller.

## Why this is an algorithmic improvement

[FrameBudget.work](src/FrameBudget.antt) adds child and continuation work.
[SoloSteps.timed](src/SoloSteps.antt) proves the length of the constructed
Rattle machine path including the outer call, its return and the final
halt. Rattle evaluates straight-line scalar expressions inside its
denotation. Calls, frame reservations, returns and loop back-edges produce
machine transitions.

Let `C(n)` count recursive invocations including the root. Both base
cases cost one invocation. Every other case adds one to the sum of its
two child counts. [StairSpec](src/StairSpec.antt) proves the laws

```text
C(n) = 2 × ways(n) − 1
2^floor(n/2) ≤ C(n) ≤ 2^n
recursive transitions = 3 × C(n) + 1
loop transitions      = n + 4
```

The growth bounds hold for the mathematical recurrence over all natural
indices. The MIR execution theorems use 64-bit indices. The loop strictly
wins for every height at least two. At zero the counts tie. At one the
loop takes one extra transition.

| Stairs | Climbs | Recursive transitions | Loop transitions |
|---:|---:|---:|---:|
| 1 | 1 | 4 | 5 |
| 2 | 2 | 10 | 6 |
| 5 | 8 | 46 | 9 |
| 10 | 89 | 532 | 14 |
| 20 | 10,946 | 65,674 | 24 |
| 45 | 1,836,311,903 | 11,017,871,416 | 49 |

These are exact counts for the constructed successful paths. Rattle may
deny a stack reservation. The proof makes no claim that resource failures
or arbitrary intermediate machine states agree across the rewrite.

The proof boundary is MIR. The [driver](mvp/stairs.py) separately checks
GCC builds against a binomial sum, choosing the positions of double steps.
It runs the original through height 24, the loop through 45 and the loop
on six larger cases including wraparound. The transition counts measure
neither elapsed time nor x86 instructions.
