# Packed projection replay

Run from the repository root with the Rattle AnTT tools on `PATH`.

```sh
python3 mir/sol/projection-chain/check.py
```

The driver packs Mixie, the full Words interpreter and the threshold
program's source recipe into the initial arena. AnTT checks each node's
representation and the meaning of the three input handles. The replay
uses the six MIR evaluator functions and derives the generator, switches
the mode, derives the Words compiler, and applies that compiler to the
source recipe. It also executes the returned builder on the packed
argument node. Each call starts with the exact bytes from the preceding
call or the checked mode write. AnTT derives the Rattle machine
executions and checks the four semantic projection results.

The certificate reads the builder directly from the compiler call's
returned bytes, decodes its MIR, and checks its equivalence to the
original Words program. It also identifies the decoded table with the
threshold execution proof, which covers arbitrary input word prefixes
under that proof's arena bounds.

The generated proof and kernel cache are written under `out/chain/`.
The expanded-projections driver can reuse its initial inputs and
evaluator definitions through `extend`.

The expanded driver also checks two mutations in temporary copies.
Zero fuel for the final call must break `executed-actual`, and an
off-by-one initial count must break `transfer`. A failure elsewhere
does not count as a successful negative test.
