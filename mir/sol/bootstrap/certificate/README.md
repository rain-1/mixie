# Native bootstrap client certificate

The certificate covers the mode-9 instance of the eight-instruction
[bootstrap client](../specialize/check.py). Its first two instructions
read the bound static mode and branch on it. The native specializer
emits a constant and an unconditional jump in their place. The
subsequent branch still tests the dynamic input. The zero path refuses
and the nonzero path loads one input word, stages it for output, and
returns the dynamic input.

[Lib.antt](src/Lib.antt) defines the source and residual instructions
once for both execution and encoding. The replay builds the native
Rattle driver, sends the exact B1 specialization request, and inserts
the 82 returned words in a fresh AnTT project. The generated
`native-packet` proof checks the entire linked packet, including the
source image, static binding, and emitted variant, against the
encoding of the programs that the proofs execute.

- `matching` proves that every input word, arena, read and write span,
  and fuel budget yields the same status, written count, return word,
  and whole post-execution arena in both programs.
- `behavior` proves the residual's observable result against an
  independent path and fuel specification. A zero input refuses when
  fuel reaches the refusal at step four. A nonzero input can fail at
  the load or emit, and exhausting fuel after a successful emit aborts
  the staged write. With at least seven steps and nonempty spans, the
  nonzero path writes only the first output word and returns the input.
- The replay changes the jump target to the refusal and the emit
  register to the dynamic input in two standalone core certificates.
  The original core certificate passes and both stock kernels reject
  each mutation at the packet equality proof.

The inputs represent validated B1 calls with unsigned words and valid
disjoint spans. An arena is represented by its word lookup function and
fuel by a unary natural. The one-word staging slot suffices because the
client can execute only one emit. The correspondence of the modeled
instructions to the [B1 evaluator](../semantics/reference.py) and the
[linked residual runner](../residual/runner.py) is by inspection. The
native executable supplies the packet as data and the proof is specific
to that packet and client. The replay checks every claim's axiom report
with the stock native natural extension enabled.

Run from the Mixie root with the sibling Rattle build available.

```sh
mkdir -p out/expanded/temp
PATH="$PWD/../rattle/antt/target/release:$PATH" \
  TMPDIR="$PWD/out/expanded/temp" python3 -B mir/sol/bootstrap/certificate/check.py
```
