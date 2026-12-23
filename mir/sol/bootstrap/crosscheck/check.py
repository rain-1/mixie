"""Compare the Python importer with the pinned compiler's own packed MIR reader."""
import argparse
from dataclasses import replace
import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "linked"))
import importer


def symbols(unit):
    for item in unit.functions:
        yield ("fn", item.id, item.name)
        for node in importer.walk(item.value):
            if node.kind == "Call" and node.fields[1].kind == "Function":
                yield ("call", node.fields[1].fields[0])
    for item in unit.declarations:
        yield ("decl", item.id, item.name)


def compare(tool, path):
    data = path.read_bytes()
    unit = importer.decode_unit(data, str(path))
    if importer.encode_unit(unit) != data:
        raise ValueError(f"{path}: Python round trip changed the artifact")
    # rattle mir writes a compiler line, length-prefixed versions, then
    # checked u32 limits. decode_unit has checked that header and its checksums.
    start = data.index(b"\n") + 1
    length = int.from_bytes(data[start:start + 8], "little")
    payload = data[start + 8 + length + 12:]
    result = subprocess.run([tool], input=payload, stdout=subprocess.PIPE, check=True)
    total = 0
    for total, (expected, line) in enumerate(
            zip(symbols(unit), result.stdout.decode().splitlines(), strict=True), 1):
        kind, ident, *name = line.split(" ", 2)
        observed = (kind, int(ident), *(json.loads(v) for v in name))
        if observed != expected:
            raise ValueError(f"{path} record {total}: {expected} differs from {observed}")
    # A bad checksum must fail in the independent compiler reader too.
    if subprocess.run([tool], input=payload[:-1] + bytes([payload[-1] ^ 1]),
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        raise ValueError(f"{path}: corrupted checksum accepted")
    print(f"{path.name}: {len(unit.functions)} functions, {len(unit.declarations)} declarations, "
          f"{total - len(unit.functions) - len(unit.declarations)} direct calls agreed")
    return unit


def replay_cases(directory, units):
    table = importer.link(units, "cases::main")
    paths = []
    for index, unit in enumerate(units):
        reduced = replace(unit,
                          functions=tuple(i for i in unit.functions if i.id in table.functions),
                          declarations=tuple(i for i in unit.declarations if i.id in table.declarations))
        path = directory / f"{index}.mir"
        path.write_bytes(importer.encode_unit(reduced))
        paths.append(path)
    compiler = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
    result = directory / "result"
    subprocess.run([compiler, "interpret", "--crate-name", "cases", "--library-crates", "core",
                    "--output", result, *paths], check=True)
    if result.read_text().splitlines() != ["returned 0"]:
        raise ValueError("trimmed multi-crate execution failed")
    print(f"Trimmed interpreter passed with {len(table.functions)} functions, "
          f"{len(table.declarations)} declarations and {len(table.edges)} call edges")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, help="override default inventory replay with custom files")
    parser.add_argument("--projection", action="store_true", help="also replay the projection fixtures")
    args = parser.parse_args()
    if args.projection and args.files:
        parser.error("--projection requires the default inventory")
    output = ROOT / "out/bootstrap"
    output.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        tool = Path(temp) / "inspect"
        subprocess.run(["bash", HERE / "build.sh", tool], check=True)
        inventory = ROOT / "out/sol/bootstrap-inventory"
        files = args.files or [inventory / f"{name}.mir" for name in ("core", "inventory", "cases")]
        units = [compare(tool, path) for path in files]
        if not args.files:
            replay_cases(Path(temp), units)
        if args.projection:
            projection = ROOT / "out/sol/bootstrap-projection"
            projected = []
            for name in ("core", "inventory", "residual", "cases"):
                path = projection / f"{name}.mir"
                if name in ("core", "inventory") and path.read_bytes() == (inventory / path.name).read_bytes():
                    projected.append(units[len(projected)])
                else:
                    projected.append(compare(tool, path))
            projection_dir = Path(temp) / "projection"
            projection_dir.mkdir()
            replay_cases(projection_dir, projected)


if __name__ == "__main__":
    main()
