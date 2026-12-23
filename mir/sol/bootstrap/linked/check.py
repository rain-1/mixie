"""Compile, round-trip and negatively test a production Rattle function table."""

import argparse
from dataclasses import replace
from hashlib import sha256
import os
from pathlib import Path
import subprocess

from importer import ImportError, encode_unit, link, read_unit, walk


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def check(work, compiler, rattle):
    work.mkdir(parents=True, exist_ok=True)
    core = rattle / "rattle/library/core/src/lib.rt"
    frog = ROOT / "mir/sol/challenges/frog/frog.rt"
    dep = HERE / "fixtures/dependency.rt"
    client = HERE / "fixtures/client.rt"

    def run(step, crate, filename, source, *imports):
        common = ["--library-crates", "core", "--threads", "3"]
        for name in imports:
            common += ["--interface", work / f"{name}.rti",
                       "--codegen-interface", work / f"{name}.rtc"]
        if step == "interface":
            common += ["--codegen-output", work / f"{crate}.rtc"]
        subprocess.run([compiler, step, "--crate-name", crate, *common,
                        "--output", filename, source], check=True)

    def source_location(name, source):
        prefix = f"fn {name}("
        for line, text in enumerate(source.read_text().splitlines(), 1):
            column = text.find(prefix)
            if column != -1:
                return str(source.relative_to(ROOT)), line, column + 1
        raise AssertionError(f"{source} has no function {name}")

    def roundtrip(crate, source, imports=(), functions=()):
        artifact = work / f"{crate}.mir"
        run("mir", crate, artifact, source, *imports)
        expected = artifact.read_bytes()
        digest = sha256(expected).hexdigest()
        locations = {f"{crate}::{name}": source_location(name, source)
                     for name in functions}
        unit = read_unit(artifact, locations, expected_sha256=digest)
        recovered = work / f"{crate}.roundtrip.mir"
        recovered.write_bytes(encode_unit(unit))
        assert recovered.read_bytes() == expected
        return unit

    run("interface", "core", work / "core.rti", core)
    run("interface", "linked_dep", work / "linked_dep.rti", dep, "core")
    core_unit = roundtrip("core", core)
    dep_unit = roundtrip("linked_dep", dep, ("core",), ("score", "alternate"))
    client_unit = roundtrip("linked_client", client, ("core", "linked_dep"), ("entry",))
    frog_unit = roundtrip("frog", frog, ("core",), ("gap", "frog_energy"))

    entry_name = "linked_client::entry"
    table = link([core_unit, dep_unit, client_unit], entry_name)
    assert {item.name for item in table.functions.values()} == {
        entry_name, "linked_dep::score", "core::slice::impl-RefSlice-a-T-3::len",
        "core::num::unsigned::arithmetic::impl-u64::wrapping_add",
    }
    declarations = {item.name: item for item in table.declarations.values()}
    layout = declarations["linked_dep::Choice"].value.fields[0]
    assert [len(fields) for fields in layout.fields[1]] == [1, 2]
    score = next(item for item in dep_unit.functions if item.name.endswith("::score"))
    alternate = next(item for item in dep_unit.functions if item.name.endswith("::alternate"))
    assert [edge.location.source for edge in table.edges if edge.callee == score.id] == [
        source_location("entry", client)
    ] * 2

    def rejects(reason, action):
        try:
            action()
        except ImportError as error:
            assert reason in str(error), str(error)
        else:
            raise AssertionError(f"expected rejection containing {reason!r}")

    missing = replace(dep_unit, functions=(alternate,))
    rejects("missing Function", lambda: link([client_unit, missing, core_unit], entry_name))
    rejects("ambiguous MIR symbol",
            lambda: link([client_unit, dep_unit, dep_unit, core_unit], entry_name))
    swapped = replace(dep_unit, functions=(replace(score, id=alternate.id),
                                           replace(alternate, id=score.id)))
    rejects("swapped MIR symbol", lambda: link([client_unit, swapped, core_unit], entry_name))

    substituted = replace(dep_unit, functions=(replace(score, packed=alternate.packed), alternate))
    mutant_path = work / "linked_dep.swapped-body.mir"
    mutant_path.write_bytes(encode_unit(substituted))
    original = (work / "linked_dep.mir").read_bytes()
    rejects("differs from the expected build artifact", lambda: read_unit(
        mutant_path, expected_sha256=sha256(original).hexdigest()))

    frog_table = link([core_unit, frog_unit], "frog::frog_energy")
    assert {item.name for item in frog_table.functions.values()} == {
        "frog::frog_energy", "frog::gap", "core::slice::impl-RefSlice-a-T-3::len"
    }
    gap = next(item for item in frog_table.functions.values() if item.name == "frog::gap")
    assert sum(edge.callee == gap.id for edge in frog_table.edges) == 2
    assert {node.kind for node in walk(gap.value) if node.wire_type == "BinaryOp"} == {
        "Lt", "Sub"
    }
    print(f"Round-tripped four production MIR files, including {len(core_unit.functions)} core "
          f"functions and {len(core_unit.declarations)} core declarations.")
    print("Linked the multi-crate example and Frog; missing, ambiguous and swapped callees rejected.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=ROOT / "out/sol/linked")
    parser.add_argument("--compiler", type=Path,
                        default=Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")))
    parser.add_argument("--rattle-root", type=Path, default=ROOT.parent / "rattle")
    arguments = parser.parse_args()
    check(arguments.work_dir, arguments.compiler, arguments.rattle_root)
