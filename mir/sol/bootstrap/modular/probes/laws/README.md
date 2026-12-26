# Stock checks for direct generation

From the bootstrap directory on kbld.uk, with the reviewed binaries and
native Nat configured by scaleenv, run:

```sh
taskset -c 5 python3 modular/probes/laws/run.py \
    "$ROOT/mixie/mir/sol/bootstrap" "$(mktemp -d "$ROOT/p6-XXXXXX")/run"
```

The explicit bootstrap argument selects the integrated source tree. The
recorded run used revision 7339c12. The probe generates FastTake at width
16 and FastOffsets from the current instruction-table sources. It requires
the direct generators to leave the stock normalization probe path absent.

The generated modules elaborate together from an empty project cache.
Separate stock new and proved invocations replay the complete cache and
report batch-law, region-law, walk-law and full-blocks-law with zero axiom
dependencies. Native Nat dependency counts are retained in the evidence.

Each negative control changes one implementation equation, leaving the
law types and proof terms intact. FastTake drops one recursive cursor
increment. FastOffsets feeds lane b to the mixer for lane a. Each control
uses a fresh project containing the other valid module. Stock elaboration
must reject it with TypeMismatch at batch-law or walk-law respectively.
Kernel replay covers the well-typed generated modules because elaboration
rejects the mutants before it can emit the targeted law objects.

For the release configuration, add `--width 8` and use a fresh directory.
[The width-eight replay](reviewed.jsonl) checked the reviewed source digests
after the input checks were strengthened. Both implementation mutations
were rejected at their respective law declarations.
