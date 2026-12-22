# Running Mixie in MIR

## Plan and acceptance criteria

1. Use the existing first-order program `Stage.M` unchanged. Lower an
   ordinary recursive evaluator to Words MIR. It must handle both folds,
   all six environment slots, opaque quotes and operands, and every
   constructor. There must be no special case for M or for the dictionary.
2. Seed that evaluator with the direct MIR pass. At run time supply only
   M and the Words dictionary. Run M on itself, reproduce the generator,
   derive a compiler and use it to compile the evaluator's own functions.
   Require the same residual MIR as the seed, down to every operand.
3. Check the observed artifacts against the tree semantics and the
   complete function table against the existing Rattle machine theorem.
   Recheck in a clean cache with both kernels. Mutations of the observed
   data and residual code must fail.
4. Exercise a separately compiled recursive program and a memory loop.
   Distinguish machine preservation, validation of a particular output
   and a general refinement proof for all executions of the evaluator.

## Reproduce

Use the [Rattle toolchain](README.md#reproduce) and an x86-64 Linux host.
From the repository root run

```sh
make -C mir tools
make -C mir bootstrap-test
cmp out/bootstrap/seed.mir out/bootstrap/rebuilt.mir
make -C mir bootstrap SOURCE=mvp/examples/factorial.word
out/bootstrap/custom/compiled 5 0
```

The last command prints 120. The custom target accepts a Words source
path relative to `mir/`. It runs the whole bootstrap and uses the rebuilt
evaluator to compile your program. It writes the resulting proof to
`out/bootstrap/custom/src/Lib.antt`. The usual Words build can also
load the recovered compiler with `--compiler out/bootstrap/compiler.tree`.

The self-application target is the structural Mixie program
[`Stage.M`](src/Stage.antt). The [six-function evaluator](mvp/mixie.word)
and M together form the executable implementation. This is a separate
implementation from the original Scheme optimizer. No specializer
instruction or dictionary-specific branch appears in the evaluator.

## The loop

1. [bootstrap.py](mvp/bootstrap.py) translates the evaluator into
   `Words.Code`. The direct pass `version blank` on its interpreter
   MIR supplies the seed. AnTT prints the inputs M, the dictionary and
   the encoded functions. No generator or compiler image is supplied.
2. [tree_machine.py](mvp/tree_machine.py) executes the seed MIR directly
   using word arrays and recursive calls. It knows nothing about tree
   tags. The first call runs `interpret M M M`. The result is a handle
   to the generator in the same array.
3. Two runs of the generator on M and the dictionary produce another
   copy of the generator and a compiler. The compiler runs on each
   encoded source function. The three calls and the six compilations
   share an arena. The harness checks every previous node for changes
   across each call. The reference bootstrap used 32,173 words.
4. [StageArena.antt](src/StageArena.antt) reads the returned builder
   trees from a sparse snapshot of the reachable cells, then uses
   `StageWords.decode` to obtain the rebuilt MIR. Only this readback
   produces `rebuilt.mir`. The build compares its bytes to `seed.mir`
   and checks the parsed function table, including local counts.
5. The C backend renders the rebuilt MIR. A replay through the resulting
   `mixie.so` must reproduce every cell and every output handle. The
   rebuilt evaluator separately bootstraps and compiles Fibonacci, an
   array sum and any requested program. Each gets its own certificate.

## Arena contract

Word 0 holds the first unused address. Word 1 holds the static root,
or zero to execute a residual. Slots 2 through 7 hold `x, s, l, r, u, v`.
A fold computes its two recursive results in call-local variables before
installing these slots. The inner expression evaluator only reads them.
Index 8 always denotes `arg`. All other nodes have the layout

```text
63             48 47             32 31              8 7           0
+----------------+----------------+------------------+-------------+
| right handle   | left handle    | payload index    | kind + tag  |
+----------------+----------------+------------------+-------------+
```

The low nibble agrees with `Stage.tag`. The high nibble distinguishes
the two kinds of key and the six primitives. Payloads are 24-bit keys,
builder IDs or indices into the separately checked operand table.
Unused child slots are zero. The reader rejects missing cells, forward
references, cycles, unknown descriptors and incorrect arities. Its
128-level depth limit applies to these certificates. Exhaustion sets the
cursor to 65,537 and the harness rejects the run. There is no collector.

The `preserves` theorem proves that pushing a new word at the allocation
cursor preserves every older root at every read depth. The `fresh`
theorem proves that decoding the new root reads its children solely
from the old heap. These are general proofs for the packed heap model,
including DAGs with shared children.

In [Words.emit](src/Words.antt), loads and stores with the otherwise
unused callee field set to 1 use a 16-bit index. Only the evaluator build
opts in. The normal Words frontend always sets this field to 0 for
memory instructions and retains its 8-bit index. Use the bootstrap
target for `mixie.word` so it receives the large arena.

## What the proof covers

The emitted `out/bootstrap/src/Lib.antt` exposes the following checks.

| Declaration | Checked statement |
| --- | --- |
| `packed` | All packed input roots read back as the supplied trees. |
| `booted`, `fixed`, `derives` | The three observed results match self-interpretation, reproduction and compiler generation. |
| `projections` | In tree semantics, the recovered generator yields the compiler for any interpreter, its compiler yields the specialization for any source, and that specialization agrees with interpretation for any dynamic input. |
| `works` | For every supported Words module, using the recovered compiler in tree semantics preserves Rattle machine outcomes and event traces in both directions. |
| `executed`, `identical`, `validated` | All observed builder trees agree with compiler execution. Decoding them yields exactly the checked MIR table with the same machine behavior as its source interpreter MIR. |

Both kernels recheck the certificates in a fresh cache. Mutations of
the generator, compiler, returned builder and serialized MIR must fail.
A small [upstream-machine probe](mvp/Probe.antt) runs the evaluator's
`hits` function on matching and mismatched symbol keys with actual
Rattle memory in the original and residual programs.

The [packed refinement](REFINEMENT.md) and
[upstream correspondence](UPSTREAM.md) connect accepted replays of the
six functions to tree evaluation in both modes. The additional
`make -C mir refine-test` target proves self-application through Rattle's
`enter` from the initial bytes alone. The native runs retain their own
per-run checks.
