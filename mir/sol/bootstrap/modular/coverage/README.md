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
the tagged nodes in encoding order. It finds five missing entries in total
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

## Expanded scratch grammar

[RIV-219](https://linear.app/river000/issue/RIV-219) enables exactly
`Rvalue.VariantOf`, `Statement.Switch`, `Statement.Unreachable`, the `Arm`
structure and `IntTy.U128` in a scratch grammar. The last entry names
a type. Support for large integer literal encodings has not changed.

Both the 43-module reference and 45-module staged graph now prove exact
decode/encode round trips for **all four units (4,603 bytes)**. The two
graphs share the expanded grammar and public statements. On the staged
side the two stock kernels additionally check the four Take and Offsets
laws and, in a separate project, open decoder and encoder substitution.
All audited claims have zero axiom dependencies. Returning an empty
inventory and omitting the U128 tag each fail at the intended proof.
[Source and tool pins](diagnosis.json) · [Graph and law checks](expanded.json)

To replay both experiments with the pinned tools, choose a fresh
scratch directory and run from the repository root.

```sh
make -C mir test-modular-coverage MODULAR_WORK="$PWD/out/coverage"
```

The two scratch codecs agree on a wider input domain than the original
fixture. The extension **changes** the original decoder's answer on three
units. The staged equivalence is relative to the expanded reference.
Neither the pinned fixture nor the eligibility rules have been updated.
