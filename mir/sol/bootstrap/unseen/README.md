# Unseen Rattle differential fixture

From the repository root, with the Rattle checkout beside Mixie and its Antt
toolchain built:

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
python3 -B mir/sol/bootstrap/unseen/check.py
```

The check compiles core, the reconciliation client, and its test harness from
source with `.tools/rattle`. It interprets the compiler-emitted MIR and replays
the same linked entry through the lowering machine. Both executions must return
zero. Build outputs live in `out/unseen2`. Set `RATTLE_BIN` or `RATTLE_ROOT` to
override the compiler or checkout.

The client traverses a borrowed array of adjustments, calls a helper for each
entry, and matches an enum with variants carrying zero, one, or two words. It
returns a second enum with one-word and three-word payloads. The harness checks
an exact-threshold success with two writes, a minimum-balance refusal after
traversal, and a capacity refusal on empty input. Each case checks every journal
word, including the sentinels outside the mutable slice.
