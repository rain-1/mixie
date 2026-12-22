# Checking global definitions and inductive eliminators

Run `make -C mir globals` after [building the tools](README.md#reproduce).
It prints two inferred types in postfix encoding and two generated MIR
functions. It then builds fresh declarations in the proved Rust kernel,
checks their packed rows, compares the results and runs two mutation tests.
For a fresh cache, both proof kernels and the full suite, run
`make -C mir verify`.

## What the specialization decides

The [runtime example](RUNTIME.md) computes a type from parity. Here the
input is a **definition** that must supply a value of that type for
every natural number. Its body has two methods, one for each possible
value of the bit. In core notation the original declaration is

```text
P b       = Bit.elim (λ _. Type 0) Nat Bit b
choose n  = P (odd n)
witness   : (n : Nat) → choose n
witness n = Bit.elim P zero low (odd n)
```

The expected type of the first method is `P low`, which reduces to
`Nat`. The second must inhabit `P high`, which reduces to `Bit`. In
the fixture the motive is written inline. Reversing the static choice
of types in both the motive and the declaration of `choose` reverses
the method obligations.

[Candidates](src/Candidates.antt) constructs these variants by editing
the relevant slots of the packed fixture. The two dynamic bits choose
the two method bodies independently. False selects natural zero and
true selects the low bit.

| Generated function | zero, zero | zero, low | low, zero | low, low |
| --- | --- | --- | --- | --- |
| `nat-bit` | reject | accept | reject | reject |
| `bit-nat` | reject | reject | accept | reject |

## Where the proof starts

[Signature](src/Signature.antt) reads the same immutable packed image
as the normalizer. A `Linked` witness ties the global ID to an entry, both
word handles, [decoding proofs](src/Decode.antt) for its type and body,
and closure checks for both texts. Only transparent, monomorphic,
non-native definitions with bodies qualify.

[Judgment](src/Judgment.antt) generalizes the previous bidirectional
checker over that image. A `Synth` derivation gives the inferred type
of a term, and `Typed` checks a term against a given type. The global
rule requires three pieces of evidence.

1. The body carried by the linked reference equals the decoded body
   syntactically. This protects evaluation from a substituted body
   with the right ID and even the right type.
2. The declared type itself has a universe in the empty context and
   evaluates there to the type returned by the rule.
3. The declared body checks against that type in the empty context.
   Every referenced definition incurs the same obligations recursively.

[Globals.sound](src/Globals.antt) turns a positive verdict into a
`Declared` proof containing the row witness, formation derivation,
evaluation equation and body derivation. [Declarations](src/Declarations.antt)
applies this theorem to all six globals in the [image](src/RuntimeImage.antt).

| ID | Name | Checked type |
| --- | --- | --- |
| 7 | invert | Bit → Bit |
| 8 | odd | Nat → Bit |
| 9 | even | Nat → Bit |
| 10 | choose | Nat → Type 0 |
| 11 | double | Nat → Nat |
| 12 | witness | (n : Nat) → choose n |

Checking `witness` leaves `n` as a variable. The [source evaluator](src/Closure.antt)
keeps the complete application of an eliminator when its scrutinee is
neutral. Quotation preserves the family, universe argument, motive,
methods and scrutinee. This lets conversion compare the open result
of the body with `choose n` without testing particular numbers.

## Deriving an eliminator type

The schema in this example has a single plain, closed sort in Type 0, no
parameters or indices and two constructors. Both may be points, or
the second may have one direct recursive field. The checker inspects
the declaration shape, universe, dimensions and empty faces. It
reconstructs the dependent function type from that shape. For the
recursive case the type is

```text
(P : Nat → Type u) →
P zero →
((x : Nat) → P x → P (succ x)) →
(x : Nat) → P x
```

For Bit the two method types are `P low` and `P high`. An applied
ELIM and a packed CASES prefix both use ordinary dependent application.
The motive universe comes from the packed ELIM. In particular, a
motive returning Type 0 needs level 1.

The induction rule requires a formation derivation for this entire
type. [Eliminator.infer](src/Eliminator.antt) also places it in MIR
memory, replays the recursive normalizer and proves the written stream
is the quotation of the very value used by the synthesis rule.
[GlobalTests](src/GlobalTests.antt) checks induction at an arbitrary
motive and rejects a step returning its hypothesis at `x` when a
result at `succ x` is required.

## From method obligations to generated code

[Methods](src/Methods.antt) handles a lambda whose body eliminates a
two-point sort with a closed motive and two nullary constructor methods.
For each branch it constructs the motive applied to that point. The
MIR normalizer writes the expected type to memory. A second MIR function
checks that buffer against the proposed constructor's family. Both
executions carry [replays](src/Replay.antt). AnTT combines the answers
and requires agreement with checking the entire original declaration.
For example, corrupting the transitive dependency `invert` can leave
both branch comparisons successful. The failed declaration check then
blocks specialization.

[ProjectMethods](src/ProjectMethods.antt) requires certificates for all
eight combinations before the [compiler generator](src/ProjectBits.antt)
can consume their decision table. Its main theorems are

* `end-to-end` pairs the generated MIR execution equation with both
  method certificates and the whole-declaration verdict.
* `agreement` equates the source verdict with the compiled result.
* `accepts` recovers a typing derivation for the packed definition.
* `rejects` supplies evidence of a wrong family in the first or second
  method. This is a concrete mismatch in the computed normal forms.

## Validation and remaining work

[The Rust harness](tests/runtime.rs) asks the pinned proved kernel to
derive and declare the two data types. [The test](test_globals.py)
rechecks all six definitions at their original addresses and compares
the entire MIR stream with Rust inference for both eliminators at
levels 0, 1 and 3. It runs each candidate in a fresh process. Only the
specific unexpected-data-type refusal counts as a negative example.
It also requires the proofs to fail if the second method is checked
at the first point, or the induction hypothesis is moved to the successor.

The formal guarantee is relative to the fragment's rules and immutable
image. The Rust snapshot reader, relocation and completeness of the
exported rows remain trusted. The Rust comparisons are tests of agreement.
The schema checks the fields that determine these typing rules and
ignores cached derived types. It does not certify the kernel's general
declaration derivation algorithm. Fuel bounds recursive checking and
execution. Exhaustion supplies no decision. The [replay assumptions](ARENA.md#representation-and-proof-boundary)
include private memory and successful frame reservations.

The general source checker runs in AnTT. MIR handles normalization and
the two method comparisons here. Only the resulting finite decision
table goes through all three projections. The [vector example](VECTORS.md) extends
this work to a parameterized family with a natural index and conversion
of open eliminations in MIR. More general recursive fields, universe
substitutions and a proof connecting the rest of the kernel implementation
to these rules remain open.
