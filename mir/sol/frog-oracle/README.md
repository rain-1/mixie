# Frog energy oracle

From the Mixie root, run `python3 mir/sol/frog-oracle/check.py` with
Python 3.10+ and Chez Scheme. The runner uses the repository-local Chez
under `.tools/chez/usr` when its boot file is present and falls back to
`chezscheme` on PATH. It emits a deterministic JSON report and exits
nonzero on a comparison failure or if the mutant survives.

The Python oracle chooses every subset of interior stones, retains routes
with jumps of one or two indices, and minimizes the sum of absolute
height differences along complete routes. Empty and singleton inputs
each have one zero-cost route. The Chez runner reads and evaluates the
actual `frog-energy` definition from `challenges/arena/decisions.scm`. It
also evaluates an in-memory mutation of the same definition that drops
the two-step alternative.

[fixture.json](fixture.json) specifies the exhaustive input domain and
explicit results for the sample, positive and zero ties, descending
heights, and three u64 boundary cases. All u64 fixture heights fit in a
word. In the first case the minimum equals the maximum u64. In the
second, an alternative route costs 2^64 while the minimum is 2. In the
third, the minimum itself is 2^64. Python and Chez both use exact
integers here. These cases measure the mathematical costs at the u64
boundary. Fixed-width execution and proofs are outside this run.

## Recorded run

- Mixie base `e6a7406220dac7537133667b02e68d68594a0752`.
- Clean Rattle sibling at `3237c1496bb7566637d2bacf51c67d8c984d4e56`.
  The oracle requires only Python and Chez at runtime.
- `time -p python3 mir/sol/frog-oracle/check.py` passed in 0.41 seconds
  elapsed on the supplied worktree.
- Exhaustive case counts for lengths 0 through 7 were 1, 4, 16, 64, 256,
  1,024, 4,096 and 16,384. All 21,845 exhaustive inputs, four explicit
  examples and three separate u64 cases agreed with the arena.
- The one-step-only mutant differed on 19,328 exhaustive inputs. The first
  counterexample was `[0, 1, 0]`, with arena and oracle cost 0 and mutant
  cost 2.
