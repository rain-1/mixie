# Packed terms and normalization in Rattle MIR

Run `make -C mir packed` after [building the tools](README.md#reproduce).
The demo prints a normalized dependent type and two specialized MIR
functions. It then builds fresh heaps in the Rust kernel and runs the
differential and mutation tests. Run `make -C mir verify` for the whole
project with a clean proof cache and both AnTT kernels.

## What gets specialized

The [snapshot](src/Snapshot.antt) contains two types and two terms from
the proved kernel's store. Here is one of the declarations in core syntax.

```text
choose : (A B : Type 0) (x : A) (y : B) → (the (Type 0 → Type 0) (λ t. t)) B
choose = λ A B x y. y
```

The result type reduces to `B` under four binders. The MIR normalizer
writes the whole product to memory. Its output identifies `A` and `B`
by levels 0 and 1, so a separate MIR checker can decide whether the
chosen variable has the required type. The static bit chooses the body
and the dynamic bit chooses the declared type.

| Compiled function | Body | Result type reduces to A | Result type reduces to B |
| --- | --- | --- | --- |
| `use-x` | `λ A B x y. x` | accept | reject |
| `use-y` | `λ A B x y. y` | reject | accept |

[ProjectPacked](src/ProjectPacked.antt) requires certificates for all
four cases. It feeds their answers through the existing [compiler
generator](README.md#how-self-application-works). Each residual has one
Boolean parameter, one conditional and two literal returns. Its
`end-to-end` theorem pairs a certificate with the residual execution
equation. `accepts` recovers a typing derivation for the original
declaration. `left-projection` and `right-projection` spell out the two
positive judgments independently of the addresses in the snapshot.

## From words to syntax

[Packed](src/Packed.antt) models the reads of
[raw.rs](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/kernels/proved/store/src/raw.rs)
over an immutable partial map from **byte addresses** to 64-bit words.
The tag is the low byte. Bits 13, 14 and 15 mark FULL, TASK and SHORT.
For a node the upper 48 bits give the address `p`. A four-byte alignment
is sufficient. The decoder uses these rules.

| Representation | Auxiliary value | Child count | Child i |
| --- | --- | --- | --- |
| Leaf | upper 48 bits | 0 | absent |
| SHORT without FULL | 0 | low 32 bits at p + 16 | word at p + 24 + 8i |
| FULL, including nodes with cells | word at p + 8 | low 32 bits at p + 16 | word at p + 24 + 8i |

[Decode](src/Decode.antt) builds a derivation `Rep m w t` from image
`m` and root word `w`. Each child has an equation for its slot.
A flattened APP with children `f, x, y` becomes `(f x) y`. Its
`Prefix` derivation consumes every child in order. Other supported
constructors are BVAR, LAM, PI, THE, LET and UNIV with one constant
LEVEL in a LIST. LET is expanded to a lambda applied to an annotated
argument for reduction. The fragment's type inference still requires
an annotation on a lambda used as an application head.

[Place](src/Place.antt) emits tag, left and right columns and then
independently follows the resulting indices. Every successful
`Translation` contains both `Rep m w term` and
`Placed columns 0 term`. The latter witnesses the actual list lookups
for each reachable row. The same term indexes both proofs. Missing
words, malformed arities, unsupported tags, traversal exhaustion and
oversized outputs prevent translation. Repeated subtrees are expanded
with a shared work budget. The maximum column length is 8,192 words.

[Capture](src/Capture.antt) resolves free-variable captures
from packed closures. A compact CLO uses the rank of the requested bit
in a 64-bit mask. A WCLO uses a dense slot or an index list. A successful
projection records the selection rule, child read and FVAR header.
[Resume](src/Resume.antt) also uses the slot proofs to load closed
suspended terms and initialize the MIR lexical environment.

## From syntax to normal forms

[Normalize](src/Normalize.antt) implements four recursive, directly
calling MIR functions. The driver pushes delayed arguments, consumes
them on beta reduction and opens unapplied lambdas and products at fresh
levels. Lookup follows the lexical environment, resuming a suspended
term with its saved environment. A third function normalizes arguments
of neutral heads in order. A fourth emits the enclosing prefixes of
[blocked eliminations](VECTORS.md#reading-back-a-blocked-computation).
Frames are immutable while reachable and their storage is reused after
child calls return. All four functions
use upstream loads, stores and calls on private memory.

The output buffer holds a length and a postfix stream. A free level
is `2 i`, a universe is `80 i`, and application, product and lambda
end in 24, 96 and 97 respectively. [Postfix.roundtrip](src/Postfix.antt)
proves that parsing an encoding recovers the normal form for every
value of the normal-form datatype. [Readback](src/Readback.antt)
requires a replay of the actual MIR denotation and an equation for
the entire stream against the independent [evaluator and readback](src/Closure.antt).
[PackedCheck](src/PackedCheck.antt) reads that buffer, extracts atomic
domains and a result from the product, and requires a second replay
of the recursive [scope checker](src/Scope.antt) and agreement with
the [dependent typing rules](src/Dependent.antt) on the original input.

## What the tests establish

[The Rust harness](tests/packed.rs) reads initialized fields of live
nodes constructed by the pinned kernel. It checks the raw reads against
the store accessors. [The test](test_packed.py) rechecks the relocated
fixture against a fresh heap and also tests the original addresses.

* Sixteen roots across lasting and task heaps check exact decoded syntax
  and output against a traversal using Rust's `whnf` and `inst`. Cases
  include nested binders, capture, shared subterms, an annotated beta
  redex, a three-child APP, LET and arguments under a neutral head.
* Twenty-seven queries exercise all three closure layouts, including
  absent indices and the 63/64 boundary.
* Both kernels check each of the four core declarations separately.
  Mutations shift the child offset, swap column edges and reuse level
  zero beneath binders. Each must break a proof.
* [Boundary tests](src/PackedTests.antt) cover missing fields, invalid
  words, truncated and cyclic snapshots, output exhaustion and malformed
  streams. The MIR tests also include an unused divergent argument.

## Proof boundary

The formal input is an immutable image. The Rust snapshot reader,
address relocation, allocation and pointer lifetime remain trusted.
The relations cover the fields needed by this fragment. They do not
validate global heap consistency, hash-consing, links, memo cells or
all flag metadata. The Rust comparisons are differential tests.

MIR evaluation is validated **per successful run**. There is no general
termination or completeness theorem. For example, normal order can
discard a divergent argument that prevents the strict reference evaluator
from returning a certificate. Readback accepts closed inputs on which
both computations agree. The [replay assumptions](ARENA.md#representation-and-proof-boundary)
include private memory, a single thread and successful frame reservations.

The compiled example specializes a finite table of validated decisions.
The [runtime example](RUNTIME.md) extends normalization to live closure
snapshots, linked definitions and two-constructor inductives. It uses
the same compiler generator to specialize a conversion check.
