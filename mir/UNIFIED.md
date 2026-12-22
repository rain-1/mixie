# An optimizer that optimizes its own implementation

[Unified.antt](src/Unified.antt) defines a complete shape optimization
pass as an ordinary [Stage.Tree](src/Stage.antt) program. The input
program, optimized output, optimizer and optimized optimizer all have
that same type. This lets us ask a stronger question than whether
applying the optimizer twice preserves an example's result. When we
run the optimized optimizer, does it produce exactly the same program
as the original optimizer on **every** input program?

## Reproduce

After [building AnTT](README.md#reproduce), run from the project root

```sh
make -C mir unified-test
make -C mir verify
```

The first command checks a linked, packed MIR example, checks the DP
examples and runs five negative tests. The second checks the library
and its dependencies using both kernels. The [native example](NATIVE.md)
uses this optimizer to generate a Words function and proves a property
of the resulting x86-64 executable. [EndToEnd.generated](native/packed/EndToEnd.antt)
identifies the same compiler's output for all six functions of the
[native packed evaluator](PACKED_NATIVE.md).

## The equations

Write `run p x` for residual execution, `O` for `Unified.optimizer`,
`opt p = run O p`, and `F = run O O`. All variables below are arbitrary
finite trees.

| Theorem | Checked statement |
| --- | --- |
| `correct` | `run (opt p) x = run p x` |
| `self` | `run F p = opt p` |
| `optimized` | `run (run F p) x = run p x` |
| `closed` | `opt p` contains no executable static branches or static walks |
| `stable` | `opt (opt p) = opt p` |
| `bootstrap` | `run F F = F` |

The last two equalities are **syntax equalities**. Correctness alone
would allow the optimizer to keep producing larger equivalent programs.
Here the second pass reaches exactly the same tree. No serialization or
host-side case for the optimizer occurs in the definition of `F`.

### What can be removed

A static branch tests the kind or symbol of the current static node.
A static walk reads a child answer. At a leaf that answer is the current
dynamic input. The optimizer evaluates the tests, eliminates the dead
arm, and replaces walks by `arg` when the node has no static children.
It rebuilds every `later` with its original primitive and transformed
children. This includes dynamic selection, recursion through the dynamic
input, and operations that construct MIR. Quotes stay opaque.

`computes` proves that interpreting the optimizer on a shape and a
program implements this structural transformation. `sound` only needs
the representative shape to agree on all key tests, plus the identity
law for missing child answers. In residual execution the static node
is always `arg`. Fold fusion lifts the local proof to `correct`.

For two-input interpreters the static node changes during recursion.
Applying a root fact to every descendant could silently select the wrong
branch. [UnifiedCompiler.antt](src/UnifiedCompiler.antt) instead runs
`F` on the compiler generator, derives a compiler for `O`, and uses
the resulting handler for the current node at each step of the outer
AnTT fold. Its two general theorems are

```text
compile p s         = Stage.mix p s
run (compile p s) x = Stage.interpret p s x
```

This covers the optimizer, search controller, expression rewriter and
Words interpreter. The fact-sensitive handler consumes the actual
static children when they exist. The simpler `run` theorem by itself
does not justify arbitrary changes to a two-input interpreter.

### What gets cheaper

[UnifiedCost.antt](src/UnifiedCost.antt) counts visits to syntax nodes
by the residual evaluation equations. A static branch visits its selected
arm. A dynamic primitive evaluates both arguments. The dynamic fold
visits both children of binary nodes. Quotes count as leaves.

```text
visits (opt p) ≤ visits p
work O x = work F x + 2 × nodes x
work F x < work O x
```

For the 39-node optimizer the step cost falls from 37 visits to 35.
Optimizing that tree takes 1,365 visits instead of 1,443. This measure
excludes allocation, physical instructions and the cost of obtaining
`F`. It makes no wall-clock prediction.

## Packed memory

[UnifiedRun.antt](src/UnifiedRun.antt) packs only the original optimizer,
a client and a datum. Each line uses the result pointer and arena from
the preceding invocation. In particular the second call passes the
first **returned** pointer as both code and data.

```text
O(O)                                 → F
F(F)                                 → F
F(branch (form 0) (pair walkL walkR)
                  (quote arg))       → pair arg arg
(pair arg arg)(quote arg)            → pair (quote arg) (quote arg)
```

Each call has an upstream Rattle execution witness with at most 65
caller entries. The result trees are read back from allocated bytes.
The test rejects swapped arms, a fictitious third visit saved per node,
a wrong output program, a stale result pointer and an incorrect search
bound. The proof driver starts the four invocations. General arena
capacity and termination bounds remain open.

## Applying it to the DP optimizer

[UnifiedPlan.antt](src/UnifiedPlan.antt) compiles search and rewriting
through the same handler. It runs `F` on the generated searcher,
fact projection, generated rewriter and final gate before executing
each. The rewriter is specialized on the projected search result.
The gate reads the candidate pair and returns either the full candidate
or `arg` to keep the original loop. Exhaustion and zero savings both
reject, while depth zero is a genuine hit.

`schedules` proves exact agreement with `Phases.optimize` for every
plan and bound. `value` and `no-more` transfer the existing result and
conditional-count theorems to this path. [Concrete checks](src/UnifiedChecks.antt)
reduce a no-gain copy, a depth-zero profitable rewrite and a recurrence
that first stabilizes at depth two.

This unifies executable syntax for the shape pass and lets that pass
optimize the DP stages. DP expressions and plans retain their domain
representations. The outer orchestration, encoding of a plan, decoding
of the candidate and startup-prefix construction still run in AnTT.
The entire DP scheduler has yet to become one self-applicable Mixie
program. The existing benchmark continues to use its original driver.
