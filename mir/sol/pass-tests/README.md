# Delannoy pass composition

From the repository root, with the sibling Rattle tools built as described in
[the MIR workflow](../../WORKFLOW.md), run

```sh
python3 -B mir/sol/pass-tests/check.py
```

This standalone AnTT project imports Mixer. The pilot started at Mixie
`e6a7406220dac7537133667b02e68d68594a0752` and uses Rattle
`3237c1496bb7566637d2bacf51c67d8c984d4e56`.

[The proofs](src/Lib.antt) apply `PassChain.after` to Delannoy DP and
`PassEffects.simplify 3`. They prove actual acceptance, installation of
the call-free rolling row at the intermediate stage, and both directions
of successful replay agreement for every initial arena and `x + y ≤ 40`.
Both directions preserve the return value and final memory.

The first rollback case requests Paths DP on the same Delannoy input.
The final rollback case uses an effect pass with a gate that admits the
original entry and refuses the call-free entry produced by successful DP.
Both chains compute a false acceptance bit and return the original table
by reflexivity.

The command elaborates into a fresh temporary cache and replays the
artifacts with both kernels and the project's native nat, char, and string
extensions. It checks that all eleven named declarations have empty axiom
dependencies. A temporary copy then tries to use the accepted chain's
proof as an `Effects` law. The command requires exactly one rejection,
a type mismatch at `wrong-law`.
