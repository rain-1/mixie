"""Cross-check imported code with production Rattle MIR and native emission."""
import json
from pathlib import Path
import sys

from machine import Machine, Product, Unsupported, slice_arg

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[3] / "out"
sys.path.insert(0, str(HERE.parent / "linked"))
from importer import link, read_unit, walk


def main():
    directory = OUT / "sol/bootstrap-inventory"
    core = read_unit(directory / "core.mir")
    original = (directory / "core.mir").read_bytes()
    reports = {}
    for folder, crates in [
        ("sol/bootstrap-inventory", ("inventory", "cases")),
        ("sol/bootstrap-projection", ("inventory", "residual", "cases")),
        ("bta2", ("analysis", "cases")),
        ("emitter2", ("analysis", "emitter", "cases")),
    ]:
        path = OUT / folder
        if (path / "core.mir").read_bytes() != original:
            raise ValueError(f"{folder}: inconsistent core artifacts")
        units = [core, *(read_unit(path / f"{name}.mir") for name in crates)]
        linked = link(units, "cases::main")
        machine = Machine(linked)
        result = machine.run(limit=10000000)
        if result != 0:
            raise ValueError(f"{folder} returned {result}")
        reports[folder] = {
            "functions": sorted(f.name for f in linked.functions.values()),
            "operations": sorted({f"{n.wire_type}.{n.kind}" for f in linked.functions.values()
                                  for n in walk(f.value)}),
            "result": result,
        }
        print(folder, "passed", len(linked.functions), "functions")
    emitter = Machine(link(units, "emitter::emit_linked"))
    files = json.loads((OUT / "specialize2/outputs.json").read_text())
    for words in files:
        request = words[3:3 + words[1]]
        output = slice_arg([99] * 2048, False)
        scratch = [slice_arg([0] * n, False) for n in (2048, 512, 32, 4096, 512)]
        status = emitter.run(slice_arg(request), output, *scratch, limit=10000000)
        expected = words + [99] * (2048 - len(words))
        if status != Product(0, (0, len(words))) or list(output.fields[0].get()) != expected:
            raise ValueError("emitter mismatch")
    if not files:
        raise ValueError("missing native outputs")

    gaps = [core, read_unit(directory / "gaps.mir")]
    def run(name, *args):
        return Machine(link(gaps, f"gaps::{name}")).run(*args)

    data = slice_arg([8, 9], False)
    run("write", data, 1, 123)
    checks = [
        (run("read", data, 1), 123),
        (run("variant", run("construct", 19)), 19),
        (run("variant", Product(0, ())), 0),
        (run("checked_add", 2**64 - 1, 1), Product(0, (0, 1))),
        (run("storage", 8, 0), 8), (run("storage", 8, 1), 0),
        (run("cast", 123), 123), (run("counted", 30), 0),
        (run("array_len", data.fields[0]), 2),
    ]
    if any(actual != expected for actual, expected in checks):
        raise ValueError(checks)
    for name, args in [("variant", (Product(2, ()),)), ("read", (data, 2)),
                       ("write", (slice_arg([1]), 0, 3))]:
        try:
            run(name, *args)
        except Unsupported:
            continue
        raise ValueError(f"{name}: accepted invalid operation")
    priority = sorted(json.loads((directory / "coverage.json").read_text())["lowering_gaps"])
    operations = set(reports["sol/bootstrap-inventory"]["operations"])
    if len(priority) != 18 or not operations.issuperset(priority):
        raise ValueError("inventory changed")
    report = {
        "compiler": core.compiler, "cases": reports, "inventory_kinds": priority,
        "matched_native_residuals": len(files),
        "assumptions": [
            "Compiler-validated packed MIR, known direct calls and B1-validated requests",
            "x86_64 word slices, allocation-relative u64 range offsets and empty slice sentinels",
            "Nonnegative signed counters, bounded stack and finite execution limit",
            "Structural aggregates, no byte-layout or lifetime proof",
            "Differential execution in a Python machine, no verified native backend",
        ],
    }
    (OUT / "specialize2/lowering.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"18 priority kinds exercised, {len(files)} native residuals matched word for word")


if __name__ == "__main__":
    main()
