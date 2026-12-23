# B1 observation preservation for six emitted targets

Run from the Mixie root with the sibling AnTT build available.

```sh
mkdir -p out/expanded/temp
PATH="$PWD/../rattle/antt/target/release:$PATH" \
  TMPDIR="$PWD/out/expanded/temp" python3 -B mir/sol/bootstrap/law5/check.py
```

By default the checker reads the recorded [Futamura artifacts](../futamura/stages.json.xz).
Pass a sealed replay directory as the sole argument to read another recording of
the six fixtures. For each of the three accumulator and three stack programs,
the checker verifies that the first, second, and third projection paths produced
the same complete packet. It also checks the packet's embedded interpreter
image and static bindings against the corresponding separate artifacts.

The checker generates source and target entry points from their respective
instruction streams. It lifts each instruction to a function of its incoming
registers. Forward control edges bind the successor function, and pure
instructions retain a fuel step. The [AnTT semantics](Semantics.antt) reduces
constant dispatch and handles dynamic tests symbolically. Its observer accounts
for instruction fuel, load bounds, output capacity, checked addition, and
refusal. It commits the staged output prefix on return and retains the initial
arena on every failure. Each equality quantifies over all dynamic input words,
initial memory, span starts and lengths, and runtime fuel for a validated B1
call. The equality covers status, written count, return word, and the complete
post-execution arena as a lookup function.

Both stock AnTT kernels verify the six equalities. The checker requires
each axiom audit to be empty. It also exports a standalone core certificate
for the first accumulator packet. After checking that baseline in both
kernels, it substitutes a different dispatch destination and a different emit
register in separate copies. Both kernels must reject each mutated
certificate at the observation equality.

The trust boundary includes the linked packet decoder, the Python translation
from its instruction records to AnTT expressions, the correspondence of the
model with the [B1 evaluator](../semantics/reference.py) and [linked
runner](../residual/runner.py), and the native natural-number extension used by
the kernels. The packet comparison and operand binding run in Python. The
observational proofs apply to the decoded programs under their fixed static
bindings, with no specialization-law assumption. The translation supports
one call-free variant, fully bound word slots, and forward control edges. It
rejects inputs outside that fragment.

`verify(directory, packets)` in [check.py](check.py) also checks a dictionary
of named packets in an existing scratch directory. It raises if generation,
kernel checking, or the axiom audit fails.
