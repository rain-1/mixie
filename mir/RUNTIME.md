# From a packed kernel closure to a specialized conversion check

Run `make -C mir runtime` after [building the tools](README.md#reproduce).
The demo prints two normal forms and the MIR functions generated from
four certified decisions. It then builds fresh closures using the pinned
proved Rust kernel and checks the results. Use `make -C mir verify` for
a clean build and replay with both AnTT kernels.

## A type computed by recursion

The [Rust harness](tests/runtime.rs) declares a unary natural number
type and a two-point bit type. It defines bit negation and computes
parity by induction. In core notation the main definitions are

```text
odd    : Nat → Bit
odd    = λ n. Nat.elim (λ _. Bit) low (λ pred ih. invert ih) n
choose : Nat → Type 0
choose = λ n. Bit.elim (λ _. Type 0) Nat Bit (odd n)
```

The two inputs have the same text, `choose #0`. One closure binds
`#0` to two, the other to three. The normalizer writes `83 k` for the
resulting type. Here `k` is the kernel's packed pair of declaration ID
and sort index. The test uses IDs 3 and 6, both with sort index zero.

| Dynamic input | Captured value | Normal form | `is-nat` | `is-bit` |
| --- | --- | --- | --- | --- |
| false | 2 | `Nat` (12884901888) | true | false |
| true | 3 | `Bit` (25769803776) | false | true |

[ProjectRuntime](src/ProjectRuntime.antt) fixes the expected type as
the static input. The dynamic bit selects a closure. Each residual MIR
function takes just that bit, branches once and returns a literal.
The [three projections](README.md#how-self-application-works) operate
on the complete table of certified decisions. The normalizer and
comparison run while constructing the table.

## What runs where

1. **Open the closure.** [Resume](src/Resume.antt) reads the packed text
   and checks for an empty universe substitution. It finds loose de Bruijn
   indices under binders. [Capture](src/Capture.antt) resolves each used
   slot by mask rank for CLO, or by dense offset or sparse index search
   for WCLO. An unused index occupies a vacant frame. Captured free
   variables supply absolute levels, so fresh levels start above them.
   A closed suspended term gets its own code rows and an empty lexical
   environment. MIR forces it on lookup. There is no substitution pass
   through the closure text.

2. **Link the referenced rows.** The immutable [image](src/RuntimeImage.antt)
   holds byte reads below 2^48 and exported rows at
   `2^48 + 6 * id + table`. [Registry](src/Registry.antt) checks the
   fields needed for reduction. A DEF needs a monomorphic entry with a
   type slot, body, no seal and no native operation. [Decode](src/Decode.antt)
   links its body recursively and requires it to be closed. Definitions
   retain their IDs and body pointers in the [MIR columns](src/Place.antt).
   A missing dependency or a cycle that exhausts the traversal budget
   prevents certification.

3. **Reduce in MIR.** [Normalize](src/Normalize.antt) unfolds a definition
   with a fresh lexical environment and the caller's pending arguments.
   Both an applied ELIM and a packed CASES prefix supply a motive and
   two methods. A continuation saves the prefix and remaining arguments
   while the scrutinee reduces. A point constructor selects a method
   only if its family matches. The unary case passes the predecessor and
   a delayed induction hypothesis. Forcing that hypothesis resumes the
   same eliminator on the predecessor. Readback emits `45 k` for a point
   and appends `46 k` after the field of a unary constructor.

4. **Certify and compare.** A `Start` records the header checks, text
   translation, environment construction and placement. A `Resumed`
   certificate adds a replay of the actual MIR execution and
   [AgreesAt](src/Readback.antt), which equates the entire output stream
   with a separate [evaluation and quotation](src/Closure.antt).
   [RuntimeCheck](src/RuntimeCheck.antt) runs a second MIR function on
   that final memory. It checks the stream length and tag before comparing
   the type ID. A conversion certificate contains both replays and the
   equation for the returned Boolean. Unsupported outputs yield no
   certificate. They cannot silently become a negative decision.

The theorem `end-to-end` pairs each residual execution equation with its
certificate. For a true result, `conversion-proof` supplies the same
[Converts](src/Conversion.antt) judgment used by the dependent checker.
For a false result, `negative` proves that the computed normal form
differs from the requested type name.

## Validation and limits

[The test](test_runtime.py) rebuilds the two-input fixture by relocating
reachable nodes and checks it against the committed image. It also checks
17 closures at their original addresses against a traversal using Rust's
`whnf` and `inst`. These include all three capture layouts, a suspended
lambda, eight parity computations, both type choices, doubling two and
two applications of `witness n : choose n`. The latter definition uses a
dependent motive to return either natural zero or the low bit. Rust checks
the definitions and both data declarations. The four specialized results
are compared directly with Rust's `conv_ty`.

[Machine tests](src/Iota.antt) cover method order, extra arguments, scope
and family mismatches. [Snapshot tests](src/RuntimeTests.antt) exercise
missing captures, bad masks, open or sealed globals, cycles, malformed
data and resource exhaustion. Mutating the MIR to select the second
method for the first constructor or redirecting a captured thunk breaks
the coverage proof.

The proof is per successful run over an immutable snapshot. The Rust
reader, relocation and completeness of exported rows remain trusted.
This conversion example assumes well-typed declarations. The
[global checker](GLOBALS.md) rechecks all six definitions in the
fixture. The Rust comparisons are differential tests.
The [replay assumptions](ARENA.md#representation-and-proof-boundary)
include private memory, single-threaded execution and successful frame
reservations. The example uses 2,800 units of fuel and 128 words per
scratch column. The reference evaluator can require more work than
normal-order MIR, including evaluation of unused arguments.

This example uses closed, plain, monomorphic data with one sort,
no parameters or indices, and two point constructors. Only the second
constructor may have a field, a simple recursive occurrence. Nested
packed closures, nonempty universe substitutions, general recursive
globals and higher inductives remain outside it. Both the source evaluator
and MIR retain stuck eliminations under binders. The [vector example](VECTORS.md)
also exercises this path with a parameter, an index and an open tail.
