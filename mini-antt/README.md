# Mini-AnTT in Scheme

Mixie's original [specializer](../mix.scm) turned a
[23-line evaluator](evaluator.scm) into a [compiler](results/compiler.scm)
for a small dependent type theory. The compiler takes a checked term and
returns Scheme. The argument to that term can stay unknown until execution.

On four recursive programs at input 4,096, the raw output ran **2.06–2.38×**
as fast as interpretation in Chez Scheme. A separate lowering pass made a
larger difference. Two generated Rattle functions also passed the production
verifier against AnTT renderings of their inputs for **every** `u64` argument.

## Try it

Run from the Mixie root with Chez Scheme and Make.

```sh
make mini-antt
scheme --script mini-antt/run.ss mini-antt/sum.scm 0 10 100
```

Use the name of your Chez executable in place of `scheme`. The Make targets
also recognize the repository's unpacked Chez installation. The script prints
a standalone Scheme function, then 0, 55 and 5050. The input is a single
S-expression. [The sum program](sum.scm) is a fold whose result type at
every step is Nat.

```scheme
(lam n Nat
  (rec (lam i Nat Nat)
       0
       (lam i Nat (lam a Nat (+ a (suc i))))
       n))
```

To explore normalization and compilation interactively, run `scheme -q`
and enter the following.

```scheme
(load "mini-antt/compiler.ss")
(normalize '(app (lam A (U 0) (lam x A x)) Nat))
;; (lam Nat (var 0))
(normalize '(head (push 7 (nil Nat))))
;; 7
(define program (read-one "mini-antt/sum.scm"))
(define raw (compile-core (checked-unary program)))
(pretty-print raw)
(apply-fn ((run raw) '()) 10)
;; 55
(define fast (eval (compile-nat program)))
(run-nat fast 100)
;; 5050
```

Use trusted input files and generated code. The lab uses Chez `eval` and
does not impose a resource budget. The bare emitted procedures assume natural
inputs. The driver validates that boundary.

## The language

* `(U k)` inhabits `(U (k+1))`. The universes are noncumulative. `Nat` is in
  `(U 0)`. Literals are exact nonnegative integers. The primitive operations
  are `suc`, `+`, `*` and `%`. As in AnTT's native naturals, `(% m 0)` returns m.
* `(pi x A B)`, `(lam x A body)` and `(app f a)` express dependent functions,
  typed abstraction and application. A binder scopes over its body. The
  checker converts names to de Bruijn indices and compares readbacks of
  semantic types. Under a binder it introduces a fresh neutral variable.
  Open applications and eliminations can remain stuck.
* `(rec P z step n)` has type `P n`. The motive P maps naturals into one
  universe. The base z has type `P 0` and step takes an index i and a value
  of type `P i` to a value of type `P (suc i)`. This is the only recursion
  primitive. There is no unrestricted fixed point.
* `(Vec A n)` carries the length in its type. `(nil A)` has length zero.
  `(push x xs)` puts x at the front. `(head xs)` needs a provably positive
  length. Try changing the final `(suc n)` to `n` in the
  [indexed example](examples.scm). The checker rejects the possible empty case.

The Scheme frontend accepts this S-expression language. It covers a fragment
of AnTT's computational ideas. It has no cubical operations, arbitrary user
inductives, implicit-argument inference, general AnTT parser or full AnTT
conversion algorithm. For example, open primitive arithmetic can stay neutral
even when a stronger conversion procedure could simplify it. The bridge
uses the small universe for vectors and induction in the six examples.

## What self-application actually does

[Core](core.ss) checks the source once. The static argument `s` is syntax
and the dynamic argument `x` is the lexical environment. The
[semantic operations](values.ss) implement closures, neutral terms, natural
induction and readback. The ordinary interpreter explicitly passes the
current environment to each `walk` call so a delayed body sees its binder.
When specializing, Mixie descends through the syntax and the residual
`make-fn` and `make-pi` macros bind the environment at the use site.

```scheme
(mix evaluator term)                         ; program
((run (mix mix-source evaluator)) term)      ; compiler applied to term
(define generate (run (mix mix-source mix-source)))
((run (generate evaluator)) term)            ; generated compiler applied to term
```

[Test](test.ss) requires identical residual source from all three paths,
checks generator self-reproduction, exercises open normalization, rejects
ill-typed inputs and compares six examples plus 32 generated variants to
independent formulas. [Replay](replay.ss) starts a separate process, reads
the generator and regenerates the compiler with the evaluator as data.
It loads neither the original specializer nor the type checker.

[Lowering](lower.ss) is an extra, hand-written pass over the residual
program for closed Nat → Nat terms. It replaces environments with lexical
variables, drops annotations and motives, uses ordinary Scheme functions,
and lowers induction to a loop. The raw speedup excludes all of this.

### What we learned from Rust

The indexed program constructs a vector of length n+1 and asks for its head.
Rust AnTT's normalizer took about 85 μs at each of 64, 1,024 and 4,096.
The eager Scheme loop was still building every preceding element. The
result depends only on the last step. Compare the three outputs.

1. [Raw Mixie output](results/indexed.raw.scm) retains semantic closures.
2. [Lowered Scheme](results/indexed.scm) still loops and allocates a list.
3. [Projected Scheme](results/indexed-fast.scm) needs only one addition.

```scheme
(lambda (v0) (let ([v1 v0]) (+ v0 v1)))
```

The optional rewrite, enabled in `compile-nat`, requires a syntactic
successor count, a step that constructs a pair, and a head expression with
no occurrence of the accumulator. Skipping the tail relies on the pure,
total fragment. Tests keep the loop when the count might be zero or the head
reads the previous vector. For this specific program [the AnTT law](Laws.antt)
proves `indexed n ≡ n + n` by reflexivity for every natural. The general
Scheme rewrite has no mechanized correctness proof.

## Measurements on kbld.uk

Median CPU microseconds per Scheme call with input 4,096. The last column
compares the interpreter with raw specialization.

| Program | Interpreted | Raw Mixie | Lowered, before projection | Raw speedup |
| --- | ---: | ---: | ---: | ---: |
| Sum from 1 to n | 256.40 | 119.68 | 10.60 | 2.14× |
| Modular recurrence | 371.61 | 180.69 | 68.61 | 2.06× |
| Indexed vector head | 399.32 | 167.45 | 12.25 | 2.38× |
| Higher-order iteration | 438.16 | 206.13 | 18.57 | 2.13× |

With projection the indexed case took about 4.6 ns per call at all three
sizes, close to the harness cost. The important change is that the loop is
gone. Generating residual code, lowering it and compiling it in Chez took
a combined median of 300–369 μs for these four examples before projection.
That excludes checking, generating the compiler and starting the process.
Short or single-use calls may never repay compilation.

[Scheme timings](results/scheme.tsv) use 12 rotated batches per configuration,
calibrated separately, on one CPU of an Intel Core i5-9400F. The timer includes
the loop over calls, checksum accumulation and any GC during a batch. All
three functions are prepared before timing. Each batch checks its sum.
[Build times](results/build.tsv) use nine samples. The other two examples
exercise polymorphism and shadowing. Their small timings are sensitive to
call overhead.

For comparing elapsed times, the following are wall microseconds from the
same Scheme run and the [Rust normalizer probe](results/rust.json).

| Input 4,096 | Scheme interpreter | Raw Mixie | Lowered | AnTT nf |
| --- | ---: | ---: | ---: | ---: |
| Sum | 257.25 | 120.03 | 10.65 | 6,229.92 |
| Modular recurrence | 372.16 | 180.98 | 68.69 | 6,010.85 |
| Indexed vector head | 400.01 | 167.88 | 12.30 | 86.49 |
| Higher-order iteration | 439.80 | 206.83 | 18.64 | 4,660.35 |

These columns have different responsibilities. A Scheme call returns an
integer. The Rust probe measures the existing `normal_form_keeping_proofs`
operation on a checked definition, including readback and confirmation.
It excludes CLI startup and initial elaboration and takes the median of
ten calls after the first. Its output must match the unmodified CLI every
time. These are small examples on a shared server. They do not measure a
speedup of the production verifier.

## Proof boundary and reproduction

[Emit](emit.ss) renders the input syntax as AnTT independently of Mixie
specialization. [Cross](cross.py) checks [68 closed equations](results/checked.antt)
with both stock kernels and compares 18 stock normal forms. Wrong expected
output and a wrong vector length must be rejected. This tests the bridge on
concrete cases. It leaves the general meaning-preservation question open.

[The Rattle emitter](rattle.ss) accepts the modular loop shape and the exact
projected sum. [The generated crate](results/compiled.rt) promises equality
to `MiniProgram.walk` and `MiniProgram.indexed` for every `u64` input. The
loop invariant relates the current accumulator to the original recurrence
and bounds it below 65,521. The sum widens to `u128` before addition.
[Verification](verify.py) runs contracts, theorem and verdict, then independently
replays the caches. The replay permits the stock classical declarations to
load. [All 11 audited claims](results/verdict.json) report zero axiom
dependencies. Changing the increment from 3 to 4 fails invariant preservation.
This verifies two outputs against the translated terms. The Scheme checker,
translation, compiler and general backend remain outside those proofs.

For the optional checks use [the pinned sibling checkout](../mir/WORKFLOW.md)
at `3237c1496bb7566637d2bacf51c67d8c984d4e56`, Python 3.10+ and Linux.
Build the stock AnTT tools with `make -C mir tools`. For Rattle set
`RATTLE_BIN` to the matching compiler or install it as `.tools/rattle`.
The proof pipeline needs the pinned logic and generated call table.
From the Mixie root run the desired targets.

```sh
make mini-antt       # Scheme tests and fresh-process replay
make mini-cross      # stock AnTT checks
make mini-rattle     # production verdict, dual replay and wrong-update control
make mini-bench      # Scheme evaluation and compilation samples
make mini-time-nf    # builds a timed CLI in scratch space, runs the same probes
make mini-results    # check the archived numbers without rebuilding
python3 -B mini-antt/results.py out/mini-antt   # after all the above
```

The optional timing build uses Cargo offline and needs the pinned Rust
toolchain and cached dependencies. [The timing script](time_nf.py) checks
the CLI source hash and edits only its own scratch copy. It leaves the stock
tools on PATH. Set `MINI_NF_TIMER` to reuse a separately built timer. All
fresh outputs go under `out/mini-antt/`. Source and generated examples live
in different directories so rerunning an experiment cannot rewrite the archive.
