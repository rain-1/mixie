# Rolling scalar DP candidates

These are manually authored Rattle candidates for the recursive climbing and
three-strides challenges. The existing Mixie specialization outputs are a
separate experiment. These files compile from Rattle source through the
pinned production compiler.

Both candidates preserve their original source contracts. Climbing handles
zero directly and starts the loop at index 1 with window `(1, 1)`.
Three-strides handles zero and one directly and starts at index 2 with
window `(2, 1, 1)`. The loop stores the count at the current index and
the preceding one or two counts. Each iteration computes the recurrence
once and shifts the window. Both candidates take linear time and keep a
constant number of scalar locals.

The independent AnTT model proves the window equalities for any number of
iterations and shows that the additions fit in a word throughout the
contracted input ranges. Its claims concern natural-number recurrences.
The shared oracle harness checks the Rattle programs against the historical
Scheme definitions through the Rattle MIR interpreter and a native executable,
with a wrong-answer control on each execution path. It covers climbing
inputs 0–16 and three-strides inputs 0–13. The three-strides source contract
covers 0–40.

Run from the Mixie root.

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
python3 -B mir/sol/challenges/rolling/check.py climbing
python3 -B mir/sol/challenges/rolling/check.py strides
```

The check replays the five AnTT window and word-bound claims in the new and
proved kernels and checks that they have no axiom dependencies. With
`--production`, it also runs the Rattle contract, theorem, and verdict stages.
Both candidates passed replay of the linked program theorem and the function
theorem in the new and proved kernels with no axiom dependencies. Use
`--work-dir` to retain the artifacts and intermediate caches.
