# RIV-91 production Rattle operation inventory

Run from the Mixie root with the production compiler in `.tools/rattle` and the
Rattle checkout beside Mixie.

```sh
python3 -B mir/sol/bootstrap/inventory/check.py
python3 -B mir/sol/bootstrap/inventory/report.py
```

The runner writes the production `inventory.mir`, `core.mir`, harness MIR,
interpreter result, and version 1 `coverage.json` to
`out/sol/bootstrap-inventory/`. Set `RATTLE_BIN` or `RATTLE_ROOT` to override
the compiler or source checkout. The report names the compiler MIR format,
records the byte offset of every occurrence, and locates the enclosing Rattle
declaration for the entry and core helpers. Compiler-generated layouts have
artifact offsets and no source declaration.

`inventory::execute` walks a borrowed slice of tagged instructions, branches on
the dynamic register, reads the input slice, and stages output words locally.
Only `inventory::commit` writes to the mutable output slice, after a return
instruction. The linked table also reaches core's slice length helper and
`u64::overflowing_add`, along with the slice, instruction, and tuple layouts.

The production interpreter runs eight golden cases from B1's
`semantics/fixtures.json`. These cover success, both dynamic branch outcomes,
late refusal, a bounded loop, fuel exhaustion after both emits, an undersized
output after the first emit, empty input, and addition overflow. The harness
checks status, value, count, every output slot and both adjacent sentinels.
The overlap case belongs to the arena ABI. This example uses a mock ABI with
disjoint borrowed slices, two registers, two staging slots, and prevalidated
instruction operands.

Reading and linking cover every encountered wire operation. Executable
lowering of the linked table remains open. The report maps priority
lowering gaps in control, calls, enum layout, storage, slice places and
checked arithmetic to isolated functions in `gaps.rt`. Replay checks that
each corresponding MIR operation occurs in its fixture's reachable table.
The report and fixtures are scoped to this entry. Rerun the inventory as
the source specializer's modules become available.
