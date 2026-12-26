# Mini-AnTT in Scheme

Mixie's original [specializer](../mix.scm) turned a
[Scheme evaluator](evaluator.scm) into a [compiler](results/compiler.scm)
for a small dependent type theory. The compiler takes a checked term and
returns Scheme. The argument to that term can stay unknown until execution.

On [12 public programs](corpus/README.md) at input 64, raw Mixie output ran
a median **2.20×** as fast as interpretation in Chez Scheme. Both stock AnTT
kernels checked [the list fold for a real byte reader](results/list-checks.antt)
against the project's imported definition for every input list. Three
[generated Rattle functions](results/compiled.rt) passed the production
verifier for every `u64` argument.

The [first unseen evaluation](unseen/README.md) measured **2.26×** raw
speedup across 16 new programs. The [real proof clients](clients/README.md)
had a different outcome. Compared with stock checking, staging increased
CPU cost by **4.0% cold** and **19.4% warm**. Keep the staged route opt-in.
The [persistent cache](modules/README.md) reused the right definitions, but
those residuals took very little time to generate.

The [eight workstreams](ROADMAP.md) track how far these results extend.
Run `make mini-suite` for the Scheme experiments or `make mini-verify` to
include AnTT, the Rattle verifier and the archived results.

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
  of type `P i` to a value of type `P (suc i)`. There is no unrestricted fixed point.
* `(List A)` has constructors `(empty A)` and `(cons x xs)`. The right fold
  `(fold z step xs)` returns a value of the type B of z. The step has type
  `A → B → B`. A fold over an unknown list can remain neutral. See the
  [list examples](lists.ss) and the [byte reader](proofs/test.ss).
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
program for checked terms with an appropriate runtime representation. It replaces environments with lexical
variables, drops annotations and motives, uses ordinary Scheme functions,
and lowers induction to a loop. The raw speedup excludes all of this.

### What we learned from Rust

The indexed program constructs a vector of length n+1 and asks for its head.
Rust AnTT's normalizer took 77–80 μs across inputs 64, 1,024 and 4,096.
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

### Two further transformations

[Demand analysis](demand/README.md) can also project a head from a fold
whose count is a positive literal or a sum with a positive literal. It
explains each refusal and checks references under binders. [Fusion](fusion/README.md)
turns a fold over a map into a single fold. For the [dynamic example](fusion/example.scm)
the residual goes from two traversals to one and stops allocating the mapped list.
Both passes are opt-in. If the rewrite changes a dependent type's normal
form, the pass keeps the original term.

The [open-term interface](open/README.md) stages one term under an ordered
context and checks each substitution. The [module prototype](modules/README.md)
compiles each definition separately. In a 100-definition chain, an unchanged
rebuild compiled zero definitions and a change to the shared root invalidated
all 100. A separate diamond test kept an unrelated definition cached. The
in-memory interface exports Nat → Nat. A separate [persistent driver](modules/persistent.py)
also accepts List Nat → Nat and reuses validated residuals across processes.

## Measurements on kbld.uk

The [public corpus](corpus/cases.ss) covers arithmetic, recursion, higher-order
functions and indexed vectors. All 107 inputs agreed across the four execution
paths and the handwritten references. Both kernels also checked the corresponding
[107 equations](results/corpus.antt). At input 64, the ratio of interpreter to raw
Mixie median CPU time ranged from 1.66× to 3.07×. The median of those twelve
ratios was **2.20×**. A [clean repeat](results/corpus-repeat.tsv) measured
**2.33×** with a range of 1.73× to 3.14× while the broader regression
suite ran on another CPU. Each mode used 12 [rotated batches](results/corpus.tsv).
These development cases were known during implementation. They give no estimate
of generalization to unseen families.

The handwritten formulas sometimes use a better algorithm. Summing odd numbers
took about 194 ns after lowering, whereas computing n² directly took about 5 ns.
Eliminating interpreter dispatch still leaves that arithmetic optimization open.

Median CPU microseconds per Scheme call with input 4,096. The last column
compares the interpreter with raw specialization.

| Program | Interpreted | Raw Mixie | Lowered, before projection | Raw speedup |
| --- | ---: | ---: | ---: | ---: |
| Sum from 1 to n | 240.07 | 108.74 | 10.10 | 2.21× |
| Modular recurrence | 341.08 | 162.50 | 65.55 | 2.10× |
| Indexed vector head | 379.99 | 151.42 | 9.57 | 2.51× |
| Higher-order iteration | 392.94 | 182.47 | 16.73 | 2.15× |

With projection the indexed case took about 3.9 ns per call at all three
sizes, close to the harness cost. The important change is that the loop is
gone. Generating residual code, lowering it and compiling it in Chez took
a combined median of 272–345 μs for these four examples before projection.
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
| Sum | 240.45 | 108.93 | 10.11 | 5,074.62 |
| Modular recurrence | 341.60 | 162.74 | 65.69 | 5,102.27 |
| Indexed vector head | 380.70 | 151.75 | 9.59 | 76.94 |
| Higher-order iteration | 393.65 | 182.97 | 16.76 | 4,028.54 |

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

The [list checks](results/list-checks.antt) include a generic fold-map law,
its application to the exact rendered before and after terms, and an induction
proof for the rendered byte reader against `InstrTable.Bytes.value-le`.
The [test](proofs/check.py) rejects a changed fold seed and a wrong byte result.
These laws cover the rendered AnTT terms. The link to the executing Scheme
program is tested by examples.

[The Rattle emitter](rattle.ss) accepts a modular loop shape and exact residuals
for a projected sum and lexical shadowing. [The generated crate](results/compiled.rt)
promises equality to `MiniProgram.walk`, `MiniProgram.indexed` and
`MiniProgram.shadow` for every `u64` input. The
loop invariant relates the current accumulator to the original recurrence
and bounds it below 65,521. The other functions widen to `u128` before arithmetic.
[Verification](verify.py) runs contracts, theorem and verdict, then independently
replays the caches. The replay permits the stock classical declarations to
load. [All 15 audited claims](results/verdict.json) report zero axiom
dependencies. Changing the increment from 3 to 4 fails invariant preservation.
Changing 7 to 8 in the shadowing case fails its return goal. The Scheme checker,
translation, compiler and general backend remain outside those proofs.

For the optional checks use [the pinned sibling checkout](../mir/WORKFLOW.md)
at `3237c1496bb7566637d2bacf51c67d8c984d4e56`, Python 3.10+ and Linux.
Build the stock AnTT tools with `make -C mir tools`. For Rattle set
`RATTLE_BIN` to the matching compiler or install it as `.tools/rattle`.
The proof pipeline needs the pinned logic and generated call table.
From the Mixie root run the desired targets.

```sh
make mini-antt       # Scheme tests and fresh-process replay
make mini-suite      # Scheme pilots including corpus and modules
make mini-cross      # original stock AnTT checks
make mini-proofs     # corpus, emitted fold-map and imported byte reader
make mini-persistent # 13 cache and cross-process checks
make mini-clients    # imported word proofs and stock fallback controls
make mini-unseen     # frozen subject and all 112 equations
make mini-verify     # all checks including production Rattle and archive
make mini-client-bench  # paired cold, warm and edit replays
make mini-unseen-bench  # five execution modes on the sealed suite
make mini-corpus-bench  # public cases at 64, including handwritten formulas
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
