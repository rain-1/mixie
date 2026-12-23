# Climbing stairs in Rattle

[climbing.rt](climbing.rt) represents the Scheme challenge's list by its
length `n`. The two recursive calls consume one or two steps. The empty
list and the singleton each have one climb.

The contract accepts `u64` lengths through 16 and requires the result to
equal Mixie's mathematical stair count, `StairSpec.ways n`.
[Contract.antt](src/Contract.antt) proves the base cases and recurrence,
shows that the sum of the recursive results fits in a `u64`, and checks
that length 16 has 1597 climbs. The termination measure is the remaining
length. Both recursive calls strictly decrease it. The closed program
calls the function at length 6.

Run the production verifier and independent kernel replay from the Mixie root.

```sh
PATH="$PWD/../rattle/antt/target/release:$PATH" python3 -B mir/sol/challenges/check.py climbing
```
