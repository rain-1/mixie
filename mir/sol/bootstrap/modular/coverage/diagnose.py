"""Locate missing grammar entries and check the actual stock results with both kernels."""
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "reuse"))
import crates
from compile import COMPILER
from definitions import BASE, TABLE, project, command, require
from prepare import reviewed, signatures
from store import audit, digest, fingerprint, key

sys.path.insert(0, str(BASE / "instrtable"))
import schema_gen as schema
import importer

SOURCES = {"linked_dep": "linked/fixtures/dependency.rt", "linked_client": "linked/fixtures/client.rt",
           "frog": "../challenges/frog/frog.rt", "inventory": "inventory/execute.rt"}
EXPECTED = {"linked_dep": "Rvalue.VariantOf", "linked_client": None,
            "frog": "IntTy.U128", "inventory": "Rvalue.VariantOf"}
NAMES = ["RoundTrips.check-" + name for name in SOURCES]


def gaps(path):
    unit = importer.read_unit(path)
    require(importer.encode_unit(unit) == path.read_bytes(), "importer lost packed bytes")
    missing = Counter()
    first = None
    for item in unit.functions + unit.declarations:
        for node in importer.walk(item.value):
            ty = node.wire_type
            if ty in schema.ENUMS:
                if node.kind in schema.SUPPORTED.get(ty, "").split():
                    continue
                tag = ty + "." + node.kind
            elif ty in schema.STRUCTS and ty not in schema.USED_STRUCTS:
                tag = ty
            else:
                continue
            missing[tag] += 1
            if first is None:
                first = dict(tag=tag, offset=node.offset, item=item.name)
    return dict(first=first, missing=dict(missing))


def inputs(work):
    require(reviewed(TABLE), "changed pinned sources")
    work.mkdir(parents=True)
    units = work / "units"
    crates.compile_units(units, [("core", crates.RATTLE / "rattle/library/core/src/lib.rt"),
                                 *((n, BASE / p) for n, p in SOURCES.items())])
    original = crates.SOURCES
    try:
        crates.SOURCES = SOURCES
        source, info = crates.module(units)
    finally:
        crates.SOURCES = original
    for name in SOURCES:
        row = info[name]
        row.update(gaps(units / (name + ".mir")))
        require((row["first"] and row["first"]["tag"]) == EXPECTED[name],
                f"unexpected coverage for {name}")
        row["interface"] = digest(units / (name + ".rti"))
    return source, dict(units=info, core_interface=digest(units / "core.rti"),
                        compiler=digest(COMPILER), environment=fingerprint(),
                        schema=digest(TABLE / "src/Schema.antt"))


def negative(work, table, source, name):
    project(work, "RoundTrips", table)
    (work / "src/Lib.antt").write_text(source)
    result = command("antt", "check", "-j", "1", work / "src", cache=work / "cache", status=1)
    output = result.stdout + result.stderr
    (work / "negative.log").write_text(output)
    require("TypeMismatch" in output and "check-" + name in output, "unrelated rejection")
    return "TypeMismatch at check-" + name


def run(work):
    source, record = inputs(work)
    stock = source.replace("use bind, ok", "use bind, ok, error, unsupported")
    for name, tag in EXPECTED.items():
        rhs = "ok " + name
        if tag:
            stock = stock.replace("≡ " + rhs + "\n", "≡ error unsupported\n")
        record["units"][name]["stock"] = "error unsupported" if tag else rhs
    root = work / "stock"
    project(root, "RoundTrips", TABLE)
    (root / "src/Lib.antt").write_text(stock)
    command("antt", "check", "-j", "1", root / "src", cache=root / "cache")
    audit(root / "cache", NAMES, root / "audit.log")
    record["statements"] = key(signatures(root / "audit.log", NAMES))
    record["negative"] = negative(work / "false", TABLE,
                                  stock.replace("≡ error unsupported", "≡ ok linked_dep", 1),
                                  "linked_dep")
    (work / "diagnosis.json").write_text(json.dumps(record, indent=2) + "\n")
    print("PASS four stock outcomes, both kernels, false acceptance rejected")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
