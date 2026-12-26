# Parser byte-decoding cross-check

Run `make mini-proofs` from the repository root with the pinned AnTT tools
and libraries described in the [Mini-AnTT guide](../README.md).

[The Scheme test](test.ss) translates the recursion in
[InstrTable.Bytes.value-le](../../mir/sol/bootstrap/instrtable/src/Bytes.antt)
by hand to a right fold of type `(List Nat) → Nat`. It compiles that function
once. Nine cases compare the interpreter, raw residual and lowered Scheme
with an independent positional-weight reference. They cover empty input,
zero, both byte orders, zero padding, high bytes and a 128-bit value.

[The stock check](check.py) symlinks the original module into a temporary
project. Both AnTT kernels check [the rendered declarations](../results/list-checks.antt)
and audit their axiom dependencies.

* `decoded-agrees` proves by induction that the AnTT rendering of the checked
  fold equals the imported definition for every list of naturals.
* The nine `answer-*` equations compare actual lowered results with the import.
* `fold-map` proves the generic list law. `same` instantiates it for the
  rendered input and result of the [fusion pass](../fusion/README.md).

A wrong byte answer and a wrong seed in the transformed fold must fail at
the corresponding statements. Neither the translation to AnTT nor the
Scheme runtime is covered by these proofs. The surrounding parser and
whole-verifier performance remain separate questions.
