# Specializing dependent checks

Run `make -C mir dependent` from the repository root after building the
[tools](README.md#reproduce). The demo checks a function with this type.

```text
(I J : Type 0) (F G : I → Type 0) (f : (i : I) → F i)
(x y : I) (z : J) → F x
```

The term `λ I J F G f x y z. f x` checks. Changing the argument to
`y` changes the inferred type to `F y`. Changing it to `z` fails the
argument check because `z : J`. The two independent reasons to refuse
a well-typed application are a different family and a different index.

The [compiled example](src/Indexed.antt) spells the expected type as an
annotated lambda applied to an index, so the checker must reduce a beta
redex. The static bit chooses the term. The dynamic bits select the family
and index in the expected type. The emitted MIR tests the two input
locals and returns literals.

| Static term | F x | F y | G x | G y |
| --- | --- | --- | --- | --- |
| `on-x` checks `f x` | accept | reject | reject | reject |
| `on-y` checks `f y` | reject | accept | reject | reject |

## What a successful check proves

1. [Closure](src/Closure.antt) represents binders with de Bruijn indices
   and fresh variables with levels. A product stores the evaluated domain,
   the codomain syntax and its lexical environment. Applying a function
   extends that saved environment with the argument's value. Readback
   opens a binder at the current depth. [Conversion](src/Conversion.antt)
   produces equations witnessing a common beta-normal form, including
   under products and inside neutral arguments.
2. [Judgment](src/Judgment.antt) separates inference (`Synth`) from
   checking (`Typed`). Only synthesis can supply a function type to the
   application rule. Product formation takes the maximum of the domain
   and codomain universe levels. Lambda introduction opens the expected
   closure with a fresh variable. `Accepted` contains a derivation that
   the declared type has a universe, its evaluation equation, and a
   derivation for the term at that type. `sound` extracts this evidence
   from every positive source verdict. Fuel bounds recursion depth.
   Exhaustion gives no verdict.
3. [Lower](src/Lower.antt) checks the expected type, walks matching
   lambdas and products, and prepares the application site and seven
   read-only word columns. This path handles a variable applied to a
   variable with a bare type level as domain. The codomain must be a
   tree of variables and applications, and the evaluated goal must be
   neutral. The lowering keeps the codomain open. In the example the
   family is index 2 under the product binder and index 5 at the call.
4. [Open](src/Open.antt) implements the remaining rule in hand-written
   Rattle MIR. Function 0 checks the argument's type level and loads its
   value. Function 1 recursively compares heads and arguments. On the
   left, index zero selects the argument, and higher indices refer to
   the saved scope. On the right every index refers to the current
   scope. Out-of-bounds reads, unsupported visited tags and exhausted
   execution budgets cannot supply successful execution certificates.
5. [Validate](src/Validate.antt) requires the lowering equation, a
   [replay](src/Replay.antt) of the actual MIR denotation, and equality
   with the source verdict. [ProjectDependent](src/ProjectDependent.antt)
   builds this evidence for every combination of two finite input shapes.
   If a single combination lacks a certificate, `cover` returns `none`.
   Given coverage, `end-to-end` relates the replay and generated MIR
   result, and `accepts` turns a positive compiled result into
   `Accepted`. The example's `proof` applies that theorem to `f y : F y`.

## Upstream comparison

[test_dependent.py](test_dependent.py) writes each of 37 declarations
both as a core file and in the fragment's nameless syntax. It runs the
proved and new kernels separately so each negative case reaches both.
32 cases also exercise lowering and replay. They include nested indices
of the form `H c (k i)`. The other five check the source fragment and
require the narrower MIR path to decline the input.

[The Rust harness](tests/closures.rs) links the pinned proved kernel and
its store using Cargo's locked dependency graph. It constructs scopes
with between zero and 100 intervening assumptions and invokes the
kernel's own `sort_of`, `close`, `infer`, `inst` and `conv_ty`. It exports
the reachable binary applications, variable indices, captured levels,
current levels and argument types. AnTT checks the MIR verdict against
the Rust answer and the compiled result on each of 48 snapshots spanning
both closure representations. Uncaptured slots are filled with the
maximum word and never referenced by these terms.

Two mutations test the proofs. One makes MIR read a captured variable
from the caller's scope. Another makes lowering always choose the same
argument. The first breaks a concrete execution theorem and the second
breaks coverage.

## Limits

The typing theorem is relative to the fragment's inductive rules.
The tests compare those rules with upstream behavior. They do not prove
equivalence to AnTT or completeness of rejection. This example uses
[an empty global signature](src/Dependent.antt). The [global checker](GLOBALS.md)
adds definitions and inductive eliminators to the same rules. Eta
conversion and cubical operations remain outside the fragment. The Rust snapshot exporter
and its mapping to word columns remain outside the proof.

Specialization uses the [three projections](README.md#how-self-application-works)
on a finite Boolean table of certified runs. Its cost grows exponentially
in the input bits. The [replay assumptions](ARENA.md#representation-and-proof-boundary)
include single-threaded execution, private memory and successful frame
reservations. The guarantee concerns the verdict. The generated function
does not reproduce intermediate memory traffic.
[Packed terms and normalization](PACKED.md) extends this work to
checked translation of raw snapshots, flattened applications and
recursive MIR normalization under binders.
