# A verified suffix rule for scalar scores

[Verify.verify](src/Verify.antt) proves the same result and final arena for
a recursive MIR function and the exact table returned by `DP.propose`.
It applies to any scoring rule with the obligations in [Rule](src/Rule.antt)
and to every input slice represented by `Span m.mem i xs` with
`i + length xs ≤ 65536` and `Fits s xs`. The two `Checked` executions
include a successful path, an invariant for reachable states, and a
unique result and final memory for every successful replay. The source
uses call-depth budget `length xs` and the scan uses zero.

## What an instance supplies

- **Dependencies.** The empty result is a natural constant. The singleton
  tree receives the item `x` in local 5. For two or more items, the score
  receives the first two items `x, y` in locals 5 and 6, and the results
  `a, b` for dropping one or two items in locals 9 and 12. The recursive
  template fixes the two self calls to `(i + 1, n - 1)` and
  `(i + 2, n - 2)`. The scalar contracts quantify over all other
  initial local values, all arenas and all function tables.
- **Purity.** Both complete trees must pass `pure`, which allows
  skips, local binary assignments, returns and finite conditionals.
  It checks both branches and their tails. The `Computes` witness
  proves exact source execution with the original arena and exact
  captured execution leading to the supplied continuation in that
  same arena.
- **Register preservation.** On the scan, `Computes.target` hands the
  continuation local 16 with the new result and `DPScalar.Keep` for
  locals 0, 1, 2, 5 and 9. These hold the arena pointer, cursor, count,
  new head and old answer. The rotation moves 9 to 12, 16 to 9 and 5
  to 6, marks the suffix nonempty and decrements the count. The proof
  starts with an empty suffix at the end of the slice and extends it
  one cell at a time moving left.
- **Word bounds.** `empty-word`, `one-word` and `step-word` bound each
  specified result by `Word` (strictly below 2⁶⁴). `Fits` supplies the
  instance's `one-room` and `step-room` premises throughout the recursion.
  Arena validity supplies word bounds for loads, and the slice bound
  covers the address and count arithmetic.
- **Validation.** `verify` takes equality of the complete proposal and
  the proved scan, plus `DPProof.Output` for frontend round-trip and
  call freedom. The equality covers the function declarations,
  instructions and operands.

## Intermediate overflow

The generic rule permits wrapping intermediates. `one-code` and
`step-code` prove that the MIR computes the specified result, and that
result can describe modular arithmetic. For example, a singleton tree
can compute `x + 1` with `add wrapping`, set `one-room x` to
`x ≡ u64::MAX`, and specify `single x = 0`. On that domain the
instruction computes `u64::MAX + 1` as zero, which satisfies the
singleton result bound and agrees with the specification.

For a score intended to compute with non-wrapping natural arithmetic,
the instance must supply premises sufficient to prove every evaluated
arithmetic operation agrees with its natural-number counterpart. This
includes intermediates used by evaluated losing candidates. The supplied
challenge and novel instances discharge those obligations in their
scalar proofs. Checked addition and multiplication require a `Word`
bound for each operation's result. Checked subtraction requires the
subtrahend to be at most the minuend. In particular, the novel instance
specifies the singleton result `1 + x` over naturals and its
`one-room x` requires `Word (1 + x)`, excluding `u64::MAX`.

## Instances

[Challenges](src/Challenges.antt) reuses the scalar code witnesses from
Mixer. It proves exact source and target table identity and transports
each result back to its existing `DPInstall.Contract`, with the original
`TenSpec.Fits` premise and `TenSpec.solve` result. The eight challenges
are Nonadjacent, Stair Cost, Take Ends of Pair, Segment Products, Pair
or Pay, Broken Bridge, Tilings With Holes and Decode Digits. Bandwidth
Blocks, added after the original eight, also instantiates the same rule.

[Novel](src/Novel.antt) supplies an empty result of 2, a singleton
result of `1 + x`, and the score `x + y + a + 2*b`. Its complete
proposal passes the same theorem and output checks. The module proves
that the unchanged installer declines the new source and returns its
input table, since this instance has no library entry. It also checks
the fitting sample `[3, 4, 5]` with result 38 and rules out `Fits` for
a singleton overflow and for a final score addition overflow.

## Reproduce

From the repository root with the prebuilt sibling Rattle tools described
in the [MIR workflow](../../WORKFLOW.md), run

```sh
git rev-parse HEAD
git -C ../rattle rev-parse HEAD
git -C ../rattle status --porcelain
python3 -B mir/sol/suffix-rule/check.py
```

The standalone project mounts Mixer and the pinned Rattle dependencies.
The checker creates a fresh cache under `out/sol/suffix-rule/`, runs
`antt check`, and replays its objects with
`antt-core --kernel both --allow-native-ext nat,char,string -j 3`.
It requires zero holes in the local sources and prints the dependency
and axiom report for each named claim. A scratch module requires type
mismatches for equating the new proposal to its recursive input,
classifying a load as scalar-only, and writing the live answer register
through `DPScalar.Scratch`.

The fresh run admitted 61 local declarations with zero holes. The proved
and new kernels replayed 12,790 items. All 30 named declarations reported
`axioms: none`, and all three mutations were rejected at their
declarations. The run took 10.38 seconds on this worktree.

## Trust and scope

The proof base is Mixie `f93e15e51625a3184f354fa4a41e021bfde41410`
and Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`. The replay enables
Rattle's native nat, char and string extensions. Those implementations
and the Rattle MIR semantics define the computational trust boundary.
The result concerns the fixed two-suffix source shape, its bounded Rattle
executions and the validated proposal. Scores for other dependence
patterns require another rule. Discharging arithmetic bounds for
arbitrary new scores, admitting new sources to the shared installer,
and validating executable code produced by a native compiler are
outside this proof.
