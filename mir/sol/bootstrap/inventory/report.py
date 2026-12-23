"""Inventory every MIR node in the linked entry and its layouts."""
from collections import defaultdict
from dataclasses import asdict
import json
import re
import sys

from check import HERE, OUT, CORE, ROOT

sys.path.insert(0, str(HERE.parent / "linked"))
from importer import link, read_unit, walk


# Lowering candidates for A4. Each location names an isolated Rattle function.
GAPS = {
    "Statement.Loop": "counted",
    "Statement.Exit": "counted",
    "Statement.Switch": "variant",
    "Statement.Unreachable": "variant",
    "Rvalue.VariantOf": "variant",
    "Rvalue.Extract": "variant",
    "Rvalue.Construct": "construct",
    "Rvalue.ConstValue": "array_len",
    "Statement.WithStorage": "storage",
    "Projection.Element": "storage",
    "Projection.Further": "read",
    "Rvalue.AddressOf": "read",
    "Rvalue.Load": "read",
    "Statement.Store": "write",
    "Rvalue.Cast": "cast",
    "Statement.Call": "checked_add",
    "FunctionRef.Function": "checked_add",
    "Mode.Wrapping": "checked_add",
}


def location(path, pattern):
    text = path.read_text()
    match, = re.finditer(pattern, text)
    line = text.count("\n", 0, match.start()) + 1
    column = match.start() - text.rfind("\n", 0, match.start())
    try:
        display = path.relative_to(ROOT)
    except ValueError:
        display = path
    return {"file": str(display), "line": line, "column": column}


def operation(node):
    return f"{node.wire_type}.{node.kind}"


def main():
    source = {
        f"inventory::{name}": location(HERE / "execute.rt", rf"\bfn {name}\b")
        for name in ("commit", "execute")
    }
    source["inventory::Insn"] = location(HERE / "execute.rt", r"\benum Insn\b")
    source["core::slice::impl-RefSlice-a-T-3::len"] = location(
        CORE.parent / "slice.rt", r"\bfn len\(self\)")
    source["core::num::unsigned::arithmetic::impl-u64::overflowing_add"] = location(
        CORE.parent / "num/unsigned/arithmetic.rt", r"\bfn overflowing_add\(")
    for name in ("RefSlice", "MutSlice"):
        source[f"core::slice::{name}"] = location(CORE.parent / "slice.rt", rf"\bstruct {name}\b")

    units = [read_unit(OUT / f"{name}.mir") for name in ("core", "inventory")]
    entry = "inventory::execute"
    linked = link(units, entry)
    decoded = defaultdict(list)
    items = []
    for item in (*linked.functions.values(), *linked.declarations.values()):
        site = {"artifact": item.location.artifact, "source": source.get(item.name)}
        items.append({"id": item.id, "name": item.name, "offset": item.location.offset, **site})
        for node in walk(item.value):
            decoded[operation(node)].append({"item": item.name, "offset": node.offset, **site})

    fixtures = read_unit(OUT / "gaps.mir")
    fixture_operations = {}
    for name in sorted(set(GAPS.values())):
        linked_fixture = link([units[0], fixtures], f"gaps::{name}")
        fixture_operations[name] = {
            operation(n) for f in linked_fixture.functions.values() for n in walk(f.value)
        }
    for kind, name in GAPS.items():
        if kind not in fixture_operations[name]:
            raise ValueError(f"{name} did not reproduce {kind}")

    report = {
        "version": 1,
        "compiler": units[0].compiler,
        "entry": entry,
        "location_precision": "exact packed byte offset and enclosing source declaration",
        "items": items,
        "edges": [asdict(edge) for edge in linked.edges],
        "operations": dict(sorted(decoded.items())),
        "executable_lowering": "not established for this table",
        "lowering_gaps": {kind: location(HERE / "gaps.rt", rf"\bfn {name}\b")
                          for kind, name in sorted(GAPS.items()) if kind in decoded},
    }
    (OUT / "coverage.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
