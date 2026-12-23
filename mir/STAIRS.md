# LeetCode 70 · Climbing Stairs

Mixie converts a recursive function into a loop. The original repeatedly
solves the same subproblems. The loop computes each pair of adjacent
answers once and keeps two words of state plus a temporary. The input
height stays dynamic.

At 45 stairs both programs return **1,836,311,903**. The verified returning
paths take **11,017,871,416** and **49** Rattle machine transitions.

## Reproduce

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
| `rolling.mir` | Function table emitted by the recurrence pass |
| `execution/src/StairDemo.antt` | Proof tying the analyzed input, returned bytes and exported table together |
| `client/compiled.c`, `compiled.c` | Native test renderings before and after the rewrite |
| `result.txt` | Counts from the checked formulas and native test summary |

## What Mixie changes

The following pseudocode restores local names and omits the unused second
argument. Both base values come from the input. For this problem both are 1.

```text
Input                               Generated
ways(n)                             ways(n)
  if n == 0 return A                  a = A
  if n == 1 return B                  b = B
  x = ways(n - 1)                     while n != 0
  y = ways(n - 2)                       t = b + a
  return x + y                          a = b
                                        b = t
                                        n = n - 1
                                      return a
```

The existing 13-function MIR analyzer leaves both dynamic branches in
place. The new [AnTT pass](src/StairPass.antt) runs on its decoded output.
It extracts two candidate seeds, checks their word bounds and compares
the entire canonical module against the recurrence schema. The operand
domain check and codec round trip turn stream equality into module
equality. Only a match enables code generation. Everything else returns
unchanged. The regression checks mutate addition, the second decrement
and a forwarded argument, and require identity in each case.

This is a narrow rule for one function, a fixed register layout and a
specific call pattern. It applies to other initial conditions, including
Fibonacci with seeds 0 and 1. General recurrence discovery and running
this new pass inside the self-applicable MIR analyzer remain open.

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
3. **The code that ran.** [StairDemo.generated](mvp/abstract/StairDemo.antt)
   uses the importer and analyzer execution certificate. Every successful
   analyzer replay on this input supplies the same program for the pass.
   The driver normalizes the generated bodies, prints an independent MIR
   table and checks equality again. The final theorem compares the raw
   input with that exported table.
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
