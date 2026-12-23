# Original challenges through Rattle and Mixie

The inputs are ordinary Rattle source files. Start with the [toolchain setup](../../WORKFLOW.md),
the pinned sibling Rattle checkout, production compiler at `.tools/rattle`
(or set `RATTLE_BIN`), and Chez Scheme. From the repository root run

```sh
make -C mir challenge-source
```

This builds the stack libraries if missing and runs each recursive example in
turn. Run `make -C mir stack-test` to refresh existing libraries after changes.
For a single example run `python3 -B mir/sol/challenges/check.py climbing`
with the libraries present. Add `--quick` to stop after the Rattle verdict.
Each run prints its directory under `out/challenges-rattle`. A full successful
run leaves the kernel listing, emitted function, adapted input, generated
proofs, native libraries and a JSON report there.

| Rattle source | Proved input domain | Original Scheme comparisons | Standard Mixie image words | Guarded DP |
| --- | --- | ---: | ---: | --- |
| [Climbing Stairs](climbing/climbing.rt) | length 0–16 | 17 | 94 → 94 | declined |
| [Three Strides](strides/strides.rt) | length 0–40 | 14 | 139 → 139 | declined |
| [Delannoy](delannoy/delannoy.rt) | natural coordinates with x + y ≤ 40 | 49 | 108 → 108 | rolling row installed |

The first two Scheme programs inspect only list length. We test every length
through 16 and 13 respectively, and the full 0–6 square for Delannoy.
Image size measures the standard pass at budget 3. It made zero trials on
these inputs. No timing improvement is inferred from size.

## What the checks establish

1. Production Rattle checks totality, the mathematical postcondition and
   arithmetic safety. Both AnTT kernels replay eight named declarations for
   each program, including source, contracts, termination measure, theorem,
   quotation and verdict linkage. These declarations require no axioms.
2. [The oracle](oracle.py) calls the original Scheme definitions. A separate
   test main checks Rattle interpretation and a native `--unproved` test build.
   An intentionally wrong expected value must fail on both paths.
3. [The adapter](mix.py) matches the named source definition to a unique
   function in the production verdict quotation. Direct Mixie recovery
   declines the original signature. The adapter adds arena scratch and
   argument padding, relocates self calls, moves continuations into guards
   and uses word operations on the proved domain. For the grid it also
   shares identical pure shifts and schedules the sum in dependency order.
   The Python translation is a **trusted boundary**. There is no general
   source-to-arena equivalence theorem.
4. The native importer and analyzer process that generated input. Both
   kernels check the residual certificate, layout and export. A separate
   guarded DP run proves fallback for the scalar programs. For Delannoy it
   checks the installed program against the grid contract for x + y ≤ 40
   and identifies the exported body with that program. Native outputs must
   match Scheme on all fixtures and leave the zeroed arena unchanged.
5. A separate structural matcher checks scalar seeds and exact recursive
   offsets and rejects a changed seed. It selects [handwritten rolling
   Rattle variants](rolling/README.md). Their oracle and window proofs run
   by default. Use the rolling driver's `--production` flag for the source
   proofs. These variants are independent of the standard Mixie output.

## Borrowed slices

The two library programs use production Rattle's real core. Their
[admission probe](slices/README.md) records the empty-core reference
frontend's refusal before Mixie recovery. Neither contributes to the
80 Mixie cases above.

* [Spaced Donations](spaced/README.md) uses three suffix scores. It
  matched 12 Scheme examples and faulted on the deliberately out-of-domain
  addition. Both kernels replayed the production source theorem without
  axioms. The source contract requires every candidate sum to fit in a word.
* [Frog Energy](frog/README.md) widens candidate costs to `u128`. The
  production interpreter agreed with Scheme on 21,852 cases. The rolling
  model has checked recurrence, optimality and candidate-bound proofs.
  Production Rattle also verifies the loop against the energy recurrence.

```sh
python3 -B mir/sol/challenges/spaced/check.py
python3 -B mir/sol/challenges/frog/check.py
python3 -B mir/sol/challenges/frog/prove.py --work-dir out/challenges-rattle/frog-proof
python3 -B mir/sol/challenges/slices/check.py
```
