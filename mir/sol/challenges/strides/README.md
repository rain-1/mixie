# Three strides

[Three-strides](../../../../challenges/tiers/easy.scm#L96) counts ordered covers
of a list by blocks of length one, two, or three. The Scheme function examines
only whether suffixes are empty, so [the Rattle port](strides.rt) accepts the list
length `n` as a `u64`.

The totality contract covers `0 ≤ n ≤ 40` and returns the exact natural-number
count. The [AnTT model](src/Contract.antt) counts the covers at lengths zero, one,
and two directly. For longer lists it sums the three counts for the possible
first block lengths. The bound `cover_count n ≤ 3^n` establishes that both
additions fit in a word. Recursion decreases the length at every call.
The benchmark length 13 has 1,705 covers.

Run the production verifier from the repository root with:

```sh
PATH="$PWD/../rattle/antt/target/release:$PATH" python3 -B mir/sol/challenges/check.py strides
```
