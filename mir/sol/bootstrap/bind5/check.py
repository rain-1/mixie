"""Verify a sealed source-Futamura run against the recorded bootstrap."""
import argparse
from base64 import b64decode
from hashlib import sha256
import json
import lzma
import os
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent.parent
ROOT = BASE.parents[2]
EVIDENCE = BASE / "futamura"
UNITS = ("core", "analysis", "emitter", "optimizer", "template", "projection")
STAGES = ("first", "second", "third")


def digest(data):
    return sha256(data).hexdigest()


def same(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label} mismatch")


def parents():
    graph = {"s": (), "cogen": ("s", "s")}
    for name in ("acc", "stack"):
        second, third = f"{name}_second", f"{name}_third"
        graph.update({name: (), second: ("s", "s", name), third: ("cogen", name)})
        for index in range(3):
            prefix = f"{name}_{index}"
            program = f"{prefix}_program"
            graph.update({
                program: (),
                f"{prefix}_first": ("s", name, program),
                f"{prefix}_second": (second, program),
                f"{prefix}_third": (third, program),
            })
    return graph


def verify_files(directory, recorded, archive):
    manifest = (directory / "manifest.json").read_bytes()
    same("pinned manifest digest", digest(manifest), recorded["sha256"]["manifest"])
    same("archived manifest", manifest, b64decode(archive["manifest.json"], validate=True))
    same("run results", json.loads((directory / "results.json").read_bytes()), recorded)
    entries = json.loads(manifest)["artifacts"]
    expected = parents()
    same("manifest artifact names", set(entries), set(expected))
    same("run directory entries", {p.name for p in directory.iterdir()},
         set(expected) | {"manifest.json", "results.json"})
    same("archive artifact names", set(archive), set(expected) | {"manifest.json"})
    for name, edges in expected.items():
        same(f"{name} parents", entries[name]["parents"],
             [[parent, entries[parent]["commitment"]] for parent in edges])
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"expected regular artifact: {name}")
        blob = path.read_bytes()
        same(f"{name} digest", digest(blob), entries[name]["sha256"])
        same(f"{name} archive", blob, b64decode(archive[name], validate=True))


def verify(directory, build_dir):
    recorded = json.loads((EVIDENCE / "results.json").read_bytes())
    for name, expected in recorded["sources"].items():
        same(f"source {name}", digest((ROOT / name).read_bytes()), expected)
    compiler = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle"))
    same("compiler", digest(compiler.read_bytes()), recorded["sha256"]["compiler"])
    same("driver", digest((build_dir / "driver").read_bytes()), recorded["sha256"]["driver"])
    with lzma.open(EVIDENCE / "stages.json.xz", "rt") as handle:
        archive = json.load(handle)
    verify_files(directory, recorded, archive)

    sys.path.insert(0, str(EVIDENCE))
    from backend import Store, image, pack
    from run import Program, check_closure, target_checks

    paths = [build_dir / f"{name}.mir" for name in UNITS]
    for path in paths:
        same(f"{path.name} MIR version", path.read_bytes().split(b"\n", 1)[0].decode(),
             recorded["mir_version"])
    store = Store(directory)
    source = store.get("s")
    same("linked projection graph", image(paths, "projection::project"), source)
    for name in ("s", "cogen"):
        same(f"{name} recorded digest", digest(pack(store.get(name))), recorded["sha256"][name])
    same("generator closure", check_closure(store.get("cogen"), source, source),
         recorded["generator"])

    for name in ("acc", "stack"):
        operand = store.get(name)
        program_image = Program.from_words(operand)
        for stage in ("second", "third"):
            stats = check_closure(store.get(f"{name}_{stage}"), source, operand)
            same(f"{name} {stage} closure", stats, {key: recorded[name][key] for key in stats})
        for index in range(recorded[name]["programs"]):
            prefix = f"{name}_{index}"
            program = store.get(f"{prefix}_program")
            first = store.get(f"{prefix}_first")
            for stage in STAGES:
                target = store.get(f"{prefix}_{stage}")
                same(f"{prefix} {stage} target", target, first)
                target_checks(target, program_image, program)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="sealed run directory from source-futamura")
    args = parser.parse_args()
    try:
        verify(args.directory, ROOT / "out/sw4")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"source-Futamura binding: {error}\n")
    print(f"Verified source-Futamura binding for {args.directory}")


if __name__ == "__main__":
    main()
