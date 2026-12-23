# Recursive Delannoy from Rattle source

[delannoy.rt](delannoy.rt) counts routes using horizontal, vertical, and
diagonal moves. Each axis has one route. For positive coordinates the
function recurses on the three predecessor cells, then adds their counts.
Its contract takes two `u64` coordinates whose sum as mathematical naturals
is at most 40, and returns the route count as a `u64`.

[Contract.antt](src/Contract.antt) connects the result to the length of the
list of legal `TenGrid` routes. The diagonal consumes two units of the
`x + y` termination measure. The recurrence uses a fuel lemma to identify
its count with the count at the smaller measure. `TenBounds.grid` gives the
bound for the final addition, which also bounds the intermediate sum.
The small `main` calls `delannoy(2, 3)` to keep the function reachable in the
MIR verdict.

From the Mixie root, with the [MIR workflow](../../WORKFLOW.md) tools on
`PATH`, run:

```sh
python3 -B mir/sol/challenges/check.py delannoy
```

The driver generates the contracts, theorem, and binary MIR verdict in a
fresh directory under `out/challenges-rattle/`, then replays the generated
proofs. Use `--quick` to skip independent kernel replay.
