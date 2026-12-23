# A self-applicable Rattle MIR optimizer

Mixie now runs abstract interpretation and recurrence rewriting through
one MIR entry point. The first client is the optimizer itself. We rebuild
the optimizer from the words it returns and use **that program** to
turn [Climbing Stairs](STAIRS.md) into a loop.

With the [Rattle tools](README.md#reproduce), Python 3.10+ and GCC on
x86-64 Linux, run this from the repository root.

```sh
make -C mir combined
```

| Executing table | Input at budget 3 | Result |
|---|---|---|
| Combined seed | Its own 6,305 words | One branch folded, 152 → 151 branches |
| Rebuilt optimizer | Its own 6,305 words | Identical words and MIR table |
| Rebuilt optimizer | 92-word recursive Stairs | 75-word rolling loop |
| Rebuilt optimizer | Same shape with subtraction | Unchanged |

The first fold retains the comparison, so the length stays constant.
Stairs exercises the other path. Both base cases depend on the unknown
height, so the analyzer keeps them. The recurrence pass recognizes the
two recursive calls and replaces the function. At height 45 the answer
is 1,836,311,903 on both paths. The verified counts are 11,017,871,416
and 49 Rattle transitions including halt.

## What runs inside MIR

[Combined.entry](src/Combined.antt) is slot 0 of a 15-function table.
Its body uses Rattle's own syntax.

```antt
entry = make 2
    (seq (call 5 (function 13 []) [ copy 0, copy 1, copy 2 ])
    (seq (call 6 (function 14 []) [ copy 0, copy 5, imm 0 ])
    (seq (return (copy 6)) skip)))
```

Slot 13 receives the arena pointer, input length and loop budget. It
calls the original helpers at slots 1–12, including the recursive walk,
branch folding, loop trials and rollback. It leaves the packed result
at the high end of a 65,536-word arena. Slot 14 receives that same
pointer and the cursor from local 5. On a miss it returns the cursor
unchanged. On a hit it captures the two base values before writing the
loop into the overlapping buffer. Local 6 holds the final cursor.

The [driver](mvp/combined.py) builds the seed, invokes and reloads
programs, and submits candidate tables to Rattle. It also runs the
standalone analyzer for comparison. No host step selects the rewrite
or copies data between slots 13 and 14. Importing MIR events into
packed words and loading those words into a fresh arena are separate
steps. The optimizer consumes the supported Words subset of Rattle MIR.

## Proof map

1. [Combined.Linked and total](src/Combined.antt) check the actual
   function lookups and construct a successful bounded machine path.
   The output is the encoding of `StairPass.optimize` on the module
   derived by [LawProgram.agrees](src/LawProgram.antt). The caller
   supplies the input and resource evidence. The proof derives the
   intermediate module and final output.
2. [CombinedLaw.generated](src/CombinedLaw.antt) reads the actual
   returned value and memory of **any successful replay**. For every
   pair of u64 arguments and any initial single memory block, a
   successful client call to entry 0 with result `v` and final memory
   `z` exists before the transformation iff it exists afterwards with
   that same `v` and `z`. The two programs can use different amounts of
   stack. This equivalence excludes failed reservations and does not
   equate individual execution steps.
3. [CombinedPipeline.pipeline](src/CombinedPipeline.antt) starts with
   admitted MIR, proves importer and optimizer execution, and connects
   both physical output streams to the client guarantee. Its `combine`
   variant accepts a verified importer execution, including the rebuilt
   importer in the demo. The proof uses the canonical parser on the
   proven output. Strict input validation still applies to untrusted
   images. Dead code can prevent strict re-admission of other outputs.
4. [CombinedDemo](mvp/abstract/CombinedDemo.antt) checks both tables,
   imports the seed, and constructs the first and second self-runs.
   `exists` and `stable` cover every positive generation at budget 3.
   Each generation runs the table decoded from its predecessor's actual
   bytes. `later` and `correct` apply to arbitrary fitting clients and
   budgets. Since the recurrence rewrite misses the optimizer itself,
   `reuse` also transfers bounded paths in both directions for that table.
5. [CombinedClient](mvp/abstract/CombinedClient.antt) takes the table
   from the first self-run, proves the Stairs output, and ties it to
   the exported loop and the [counting proof](src/StairResult.antt).
   `predicted` equates the stream determined by the pipeline theorem
   with the image observed by the driver.

The importer limit is 30,000 event words. The optimizer requires an
admitted, representable image of at most 16,000 words, a loop budget
of at most 16, fitting control frames and at most 65,536 predicted
visits including discarded trials. [CombinedGuard.refused](src/CombinedGuard.antt)
proves that an excessive length or loop budget returns zero with
unchanged memory for any initial arena. These two guards alone do
not validate arbitrary input bytes.

## Inspect the artifacts

Under `out/combined/`, inspect `combined/optimized.mir` for the rebuilt
optimizer, `combined/src/Lib.antt` for the seed
and rebuilt tables, `execution/src/CombinedClient.antt` for the checked
client image, `rolling.mir` for the exported function and `result.txt`
for the cost table. The `combined/mixie.so` build exports the rebuilt
optimizer. Both kernels check MIR and the driver checks the named
theorem dependencies for axioms. GCC builds receive separate runtime
tests, including larger inputs that exercise u64 wraparound.

The recurrence rule still recognizes one exact layout with two
variable base values. Self-application removes a branch in the loop
helper. It does not derive new recurrence rules or speed up the matcher
itself. Extending recognition across register layouts and verifying the
native build of this combined table remain open.
