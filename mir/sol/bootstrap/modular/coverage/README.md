# Coverage of the production MIR fixtures

[RIV-218](https://linear.app/river000/issue/RIV-218) checks the original
decoder against four real Rattle units. Each crate receives core and the
interfaces emitted before it. The linked client calls its dependency.

| Unit | Bytes | First missing entry (zero-based file offset) | Stock decode then encode |
| --- | ---: | --- | --- |
| linked_dep | 493 | Rvalue.VariantOf (144) | error unsupported |
| linked_client | 492 | none | original bytes |
| frog | 864 | IntTy.U128 (227) | error unsupported |
| inventory | 2,754 | Rvalue.VariantOf (1,219) | error unsupported |

The independent [production importer](../../linked/importer.py) traverses
the tagged nodes in encoding order. It finds four other missing entries
across the suite, including the switch arm structure. The scanner only
compares enum and structure coverage. It cannot certify primitive encodings.
The **actual outcomes** are AnTT equalities checked by both stock kernels
with native Nat and no axioms. A false success for linked_dep must fail at
that proof. The [manifest](diagnosis.json) pins inputs, interfaces, toolchain,
schema, counts and checked public statements. Two clean runs matched on kbld.uk.

Use the [fresh-client setup](../fresh/README.md) with the pinned compiler,
RATTLE_ROOT and RATTLE_BIN. From mir/sol/bootstrap, choose an unused directory.

```sh
python3 -B modular/coverage/diagnose.py "$PWD/out/diagnose"
cmp modular/coverage/diagnosis.json out/diagnose/diagnosis.json
```

These checks concern serialization. They do not execute the programs or
establish whole-program correctness. The original grammar remains pinned.
