# RIV-56 Frog Energy

This standalone AnTT project imports Mixer at
`e6a7406220dac7537133667b02e68d68594a0752`. It checks the
[Challenge 12 recurrence](../../../challenges/arena/decisions.scm#L7) over
arbitrary lists of natural heights.

[Routes](src/Routes.antt) indexes a route by the remaining stones, starting
at the first stone of the supplied list. A one-step or two-step jump
must land on a stone. On nonempty input only the last stone permits
stopping. The cost adds the absolute height change at each jump, and
the empty route and singleton stop both cost zero.

[Energy](src/Energy.antt) uses Mixer's `gap`. The `scheme-gap` lemma
equates it to the maximum of the two natural differences. Clamping a
negative Scheme difference to zero leaves that maximum unchanged because
the other difference is nonnegative. The recurrence follows the Scheme
base cases and takes the minimum of the two recursive candidates whenever
both jumps are legal.

The `witness` proof builds a route by induction on the list, prepending a
jump to the witness for the selected suffix. The comparison chooses the
two-step candidate when the totals tie. The `lower-bound` proof inducts
on an arbitrary legal route. Adding the first jump cost preserves the
suffix bound, and the recurrence's minimum is at most that candidate.
Together these proofs give `FrogSpec.Energy.optimal`.

[Checks](src/Checks.antt) proves that the recurrence returns 30 for
`[10, 30, 40, 20]`. Visiting zero-based positions `[0, 1, 3]` costs
`20 + 10 = 30`. Both first jumps are optimal on `[7, 7, 7]`, as checked
by `tied-routes`. Replacing the recurrence's minimum with maximum gives
50 on the first input, and `wrong-recurrence-refuted` uses the 30-cost
route to disprove universal optimality for that mutant.

## Replay

From the Mixie root, with the supplied sibling Rattle build at
`3237c1496bb7566637d2bacf51c67d8c984d4e56`, run

```sh
bash mir/sol/frog-spec/replay.sh
```

| Command in replay | Result | Observed wall time |
| --- | --- | ---: |
| `antt check -j 3 <project>/src` with an empty cache | 19 declarations admitted across four project modules, zero rejected, zero holes | 4.572 s |
| `antt-core --kernel both --allow-native-ext nat,char,string -j 3 --show … <cache>` | New and proved kernels passed, 10,162 items checked, all nine reported declarations had `axioms: none` | 0.778 s |
| `antt check -j 3 <scratch>/src/Checks.antt` with the added mutant claim | Rejected `wrong-sample-is-30` with a type mismatch between 50 and 30 | 0.128 s |
| Chez Scheme `--script mir/ten/reference.ss` against the arena source | Empty, singleton, sample and tie returned `0, 0, 30, 0` | 0.059 s |

The replay lists axiom dependencies for `scheme-gap`, `witness`,
`lower-bound`, `optimal`, the sample and tie checks, and both mutant
conclusions. Native extensions are enabled to match Mixer. The frog
proofs use native natural arithmetic. The Scheme source correspondence
uses the displayed recurrence and the checked gap lemma, with Chez
regressions for the source itself. MIR lowering is follow-up work.
