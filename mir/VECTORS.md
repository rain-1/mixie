# Indexed vectors and open eliminations in MIR

Run `make -C mir vectors` from the repository root after the
[initial setup](README.md#reproduce). It prints the normal form of a
partly known length, prints two specialized MIR functions and runs the
Rust comparisons and mutation tests. Run `make -C mir verify` for the
whole project with a clean cache and both proof kernels.

The example uses a uniform type parameter `A` and a varying natural
index `n`. The two [checked definitions](src/VectorTests.antt) are

```text
length  : (A : Type 0) → (n : Nat) → Vec A n → Nat
rebuild : (A : Type 0) → (n : Nat) → Vec A n → Vec A n
```

Consider counting a vector with one known element and an unknown tail.
MIR takes one recursive step. Under the two lambdas the result is

```text
λ n xs. succ (Vec.elim Bit (λ i ys. Nat) zero (λ i x ys ih. succ ih) n xs)
```

The inner elimination cannot select a method until it learns whether
`xs` is empty. Keeping that expression makes it possible to compare
types that depend on the result, even inside another elimination.

## What the checker derives

[Registry.vector](src/Registry.antt) reads the packed declaration and
discovers its natural number sort from the index. It checks that sort
against the recursive two-constructor schema. It validates one parameter
in Type 0, one index, the universe and declaration flags, the constructor
fields, their recursive indices, their targets and the empty faces.
It reads the data that determines the typing rules independently of the
cached derived types. The test image uses declaration IDs 3, 6 and 14
for Nat, Bit and Vec. The schema takes the ID as an argument.

The element field refers to `A` in the scope `A, n`. The recursive field
and constructor target refer to `n` in the scope `A, n, x`. The recursive
field does not extend this external scope. All three references thus use
de Bruijn index 1. [Judgment](src/Judgment.antt) checks `nil` at index
zero. For `cons n x xs` it checks the natural predecessor, the head at
`A`, the tail at `Vec A n` and conversion of the expected index to
`succ n`. Both constructors get their parameter from the expected type.

[Signature](src/Signature.antt) builds the following dependent type.
[Eliminator.Indexed](src/Eliminator.antt) requires formation of the whole
type, synthesis of the eliminator at its evaluated value, and a replay
of MIR writing the quotation of that same value.

```text
(A : Type 0) →
(P : (n : Nat) → Vec A n → Type u) →
P zero nil →
((n : Nat) → (x : A) → (xs : Vec A n) →
  P n xs → P (succ n) (cons n x xs)) →
(n : Nat) → (xs : Vec A n) → P n xs
```

The motive of `rebuild` returns `Vec A n`. Its step uses the induction
hypothesis at the predecessor index to construct the result at the
successor. The checker validates the step even when applied to `nil`.

## Reading back a blocked computation

[Decode](src/Decode.antt) recognizes the packed ELIM, five-child CASES
prefix and three-field CON. [Place](src/Place.antt) distinguishes the
indexed head in MIR with tag 86. Both indexed and unindexed ELIM have
tag 85 in the upstream store. [Normalize](src/Normalize.antt) saves the
eliminator prefix and suspended arguments while inspecting the scrutinee.

* For a known cons, the step gets the three fields and a delayed recursive
  call. That call takes its index from the constructor's predecessor field.
* For a free variable, `prefixes` walks the pending stack and emits saved
  heads and arguments from the outermost elimination inward. Each argument
  is normalized in its saved lexical environment. The head includes the
  family and motive universe. The indexed version keeps the parameter
  and index as well as the motive and both methods.
* After the variable, `drain` emits arguments in application order and
  finishes each pending elimination. This distinguishes a scrutinee
  `f zero` from a further argument applied to the result.

[Postfix.roundtrip](src/Postfix.antt) covers the new heads and constructors.
[Readback](src/Readback.antt) and [Resume](src/Resume.antt) certify each
successful run by replaying the MIR denotation and equating the complete
stream with a separate [evaluation and quotation](src/Closure.antt).

## What gets specialized

The body is `λ n xs ys v. v`. The eight [proposed declarations](src/VectorImage.antt)
vary its type as follows.

```text
(n : Nat) → (xs ys : Vec Bit n) →
(v : Vec S (length Bit n input)) → Vec T (length Bit n output)
```

The static choice fixes `S` and `input`. Two dynamic bits select `T`
and `output`. Both vectors have index `n`, yet counting `xs` and
counting `ys` produce different blocked eliminations. Structural
conversion cannot replace either count with `n`.

| Generated MIR | Fixed domain | Bit, xs | Bit, ys | Nat, xs | Nat, ys |
| --- | --- | --- | --- | --- | --- |
| `bit-xs` | Bit, xs | accept | reject | reject | reject |
| `nat-ys` | Nat, ys | reject | reject | reject | accept |

[VectorCheck](src/VectorCheck.antt) extracts the argument and result
types. It evaluates the argument type in its original scope using
`(λ t v. t) domain` and opens the result under `v`. Both sides now
introduce fresh variables in the methods at the same absolute levels.
Simply adding a lambda around the domain would capture a variable.

Each side supplies a verified MIR run. The checker takes the written
words from both buffers and places them in two read-only columns.
[Stream](src/Stream.antt) runs a MIR loop that compares lengths and
words. Its certificate records agreement with structural list equality.
The comparison must also agree with [checking the entire original
definition](src/Globals.antt) before specialization proceeds.

[ProjectVectors](src/ProjectVectors.antt) uses the [three finite Futamura
projections](src/ProjectBits.antt) on the certified decisions.
`coverage` requires all eight certificates. `end-to-end` ties the generated
execution to the comparison. `agreement` links the result to the original
declaration check. On success, `accepts` supplies its typing derivation
and `converts` supplies a common quotation of the two closed obligations.
On failure, `rejects` proves the streams differ and `distinct` proves
the computed normal forms differ.

## Validation and limits

The [Rust harness](tests/vectors.rs) calls the pinned kernel's data
derivation, declaration, definition checking and inference routines.
[The test](test_vectors.py) checks exact fixture regeneration and repeats
the comparisons with live addresses. It compares all 88 words of the
inferred type at each of levels 0, 1 and 3. Eleven normal forms include
the definitions, closed and partially known vectors, a vector of vectors,
nested and further-applied eliminations, and compact and sparse closures
capturing both `n` and `xs`. Each proposed definition is checked in a
fresh process. Only the specific type mismatch counts as rejection.

[Negative cases](src/VectorTests.antt) cover malformed declarations,
wrong parameters, elements and indices, an invalid step and exhausted
resources. Mutating the MIR recursive index, capturing a variable during
lowering or reading the same comparison column twice breaks the proofs.

This extension covers the vector schema and saturated eliminations on
the supported families. Arbitrary inductive telescopes, multiple indices,
partial eliminator readback and universe substitutions remain open.
The general typing algorithm and orchestration are in AnTT. MIR executes
normalization and the stream comparison. Only the finite decision table
goes through self-application. The runs use bounded fuel and private
scratch memory under the [replay assumptions](ARENA.md#representation-and-proof-boundary).
Exhaustion yields no certificate. The snapshot reader, relocation and
completeness of exported rows remain trusted. Rust agreement is tested.
A proof of equivalence to the whole Rattle checker remains future work.
