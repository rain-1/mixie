# A Rattle program that rebuilds itself

[reflect.word](mvp/reflect.word) copies a **Words module** and counts its
binary branches. Its own code is a legal input, including the recursive
call, the load, the store and the test for the branch tag. Run the experiment
from the repository root with the [MIR tools](README.md#reproduce) and GCC on Linux x86-64.

```sh
make -C mir reflect-test
```

| Input | Functions | Words | Bytes per copy | Branches | Returned u64 | Peak caller bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Inspector | 1 | 110 | 880 | 3 | 229376 | 111 |
| [Packed evaluator](mvp/mixie.word) | 6 | 1,208 | 9,664 | 21 | 1409024 | 1,209 |

The first run produces a new executable inspector. The rebuilt inspector
copies itself again and then processes all six evaluator bodies. The
rebuilt evaluator runs a packed example, allocating `pair(11, 11)` at
word 15. The driver saves the returned streams, checked MIR and regression
executables under `out/reflect/` in the repository root.

## What is executable here?

The object being copied is the same list of local counts and instructions
that [StageProgram.compiled](src/StageProgram.antt) turns into Rattle MIR.
A function takes the shared pointer and two u64 arguments and returns a
u64. Function references are indices into this list. Even a recursive
function has a finite body. No addresses, graph edges or host-side operand
tables occur in the image. Syntax sharing has no observable identity.
Copying a function preserves references to other functions by index.

[ReflectCodec](src/ReflectCodec.antt) emits a postfix stream. The
continuation precedes its instruction. The stack parser handles nested
control flow without following pointers. Numeric fields add eight to
reserve these constructor tags.

| Word | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Meaning | end | branch | break | operation | while | function | register | literal |

For example, `copy 1` becomes `9 6` and the literal `1` becomes `8 9 7`.
The two payloads of a literal hold its high and low 32-bit halves, so
even the largest u64 fits. Only an actual binary branch emits word 1.
A loop has its own tag. The proof compares the stream count with an
independent structural recursion over all bodies, including untaken arms.

[ReflectCheck](src/ReflectCheck.antt) accepts a nonempty module with
supported opcodes, comparisons, arena selectors, local counts, initialized
operands, in-range call targets, scoped breaks and final returns. Locals
0, 3 and 4 are reserved. With two parameters this leaves up to 59 user
locals. Joins intersect initialized sets and loops retain the incoming
set. The decoder also checks canonical re-encoding. An unfinished parse,
extra stack value or noncanonical literal fails. This discipline alone
does not imply termination of a client or safe execution of its own code.

## What the proof says

Let `P` be any accepted module whose encoding fits in 32,768 u64 words.
Let `n` be its word length and `b` the number of binary branches in its
syntax. Start the compiled inspector with arguments `(arena, 0, n)`.
The aligned Rattle block begins at byte address 65,536. It holds 65,536
initialized little-endian u64 words. The lower half starts with the
input. The rest can contain arbitrary words, including old output.

```text
v                         = 32768 + 65536 × b
read(out, v mod 65536, n) = some (encode P)
decode(encode P)          = some P
rebuild(n, out, v)        = compiled P
```

All words outside the half-open destination range `[32768, 32768 + n)`
are preserved. The return value locates the copy and carries the count.
The caller already knows the length. The recursive walker uses no arena
scratch. It visits one word per recursive step and accumulates the count
on return. Oversized u64 lengths return zero without accessing memory.
An empty raw stream returns 32768, but fails module admission.

The public [Copy theorem](src/Reflect.antt) contains several guarantees.

* `machine` constructs a path of upstream Rattle machine steps to the
  exact final memory and a halt step. At most `n + 1` callers are pending.
* `safe` covers **every reachable state** from that single-thread start.
  [ReflectFlow.ready](src/ReflectFlow.antt) recovers the exact value and
  memory in a return-ready state. A halted state can only report that
  value or a refused stack reservation. The machine may pause indefinitely.
  The caller bound does not guarantee provision of native stack space.
* `only` fixes the result and final block of every successful finite
  replay of the entry computation. The remaining fields establish the
  frame, readback, syntax and exact executable table.
* `behavior` proves both directions of [Words.Same](src/Words.antt)
  between the original dispatch interpreter for P and the rebuilt
  executable for every invocation, outcome and event list.

### How to audit the argument

1. [Codec](src/ReflectCodec.antt) proves `roundtrip` by induction with
   an arbitrary parser stack and remaining stream. It separately proves
   `structural`. [Admission](src/ReflectCheck.antt) proves `complete`
   and `sound`, including canonicality for arbitrary accepted streams.
2. [ReflectSelf.linked](src/ReflectSelf.antt) derives the actual MIR entry
   equation for all word arguments. [ReflectRun.run](src/ReflectRun.antt)
   inducts on the remaining stream. [ReflectMemory](src/ReflectMemory.antt)
   proves disjointness and readback using Rattle loads and stores.
   [ReflectEffects](src/ReflectEffects.antt) composes execution paths,
   replay inversion and the [single-thread invariant](src/SoloSafe.antt).
3. [Reflect.from-bytes](src/Reflect.antt) starts with successful decoding
   of a bounded prefix of an initialized block. It derives the input
   representation and its length. `ReflectSelf.universal` provides a
   canonical initial block for any fitting module.
4. [ReflectSelf.self and second](src/ReflectSelf.antt) instantiate the
   proof on the inspector. The second theorem quantifies over **any**
   fitting next input. Its function table is rebuilt from the first
   execution's returned memory. There is no assumption that the first
   copy has the right contents.
5. The generated evaluator project proves `installed`, identifying that
   second output with the six functions used for the upstream proofs.
   `rebuilt-sound` and `rebuilt-projections` establish
   [evaluator soundness](src/StageUpstream.antt) and the [projection
   laws](src/StageSeries.antt) on the recovered table. These reuse the
   existing representation and accepted-execution premises. The inspector
   itself only copies and counts branches.

## Boundaries and tests

The input is a serialized executable module provided as data. The
inspector has no access to the host instruction segment. It recognizes
branches directly and copies every field. Validation and recompilation
are explicit AnTT stages between runs. The walker alone will copy a
malformed stream of legal length. Only successful decoding permits a
new build. This milestone establishes a representation for the next
analysis across joins. The [analyzer](ABSTRACT.md) now uses this format
to produce optimized modules. The inspector remains a copy test.

The [driver](mvp/reflect.py) checks frontend agreement with the proved
inspector and constructs subsequent builds from decoded return words.
It uses the original modules as test oracles. Each generated project
checks the literal stream against the proved readback and certifies the
emitted function table. Two AnTT kernels recheck the dependencies and
three generated certificates with the project's native extensions.
Python orchestration, the text frontend, the C renderer, GCC and actual
hardware runs are outside the MIR theorem.

[Fixtures](src/ReflectChecks.antt) exercise malformed inputs and four
valid modules differing in a live literal, register or callee. The driver
also tests a poisoned destination, an exact half-arena stream of branch
tags, zero length and oversized lengths. Deliberately changing the store
mask or reading the result at the wrong offset must invalidate a proof.
