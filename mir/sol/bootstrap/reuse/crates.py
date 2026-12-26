"""An independent consumer. Round-trip each real Rattle crate without linking the producer."""
import argparse
import json
from pathlib import Path
import sys

from definitions import BASE, TABLE, project, require
from measure import MODES
from prepare import build, reviewed
from store import digest, fingerprint, prepare

sys.path.insert(0, str(BASE/"selfapply"))
from compile import RATTLE, compile_units

SOURCES = {"analysis": "bta/analysis.rt", "emitter": "emitter/emit.rt",
           "optimizer": "selfapply/optimizer.rt", "template": "template/template.rt",
           "projection": "futamura/project.rt"}

HEADER = """from InstrTable.Unit use decode-unit, encode-unit
from InstrTable.Bytes use bind, ok
from InstrTable.Pinned use unchunk
from Prim.Native.Nat use ℕ
from std.List use List, [], ◌∷◌
from std.Path use ◌≡◌, refl
"""


def module(units):
    text = HEADER
    info = {}
    for name in SOURCES:
        path = units/f"{name}.mir"
        data = path.read_bytes()
        require(data.startswith(b"rattle 178810e5606b0129 mir\n"), f"unexpected MIR format in {name}")
        info[name] = dict(source=digest(BASE/SOURCES[name]), mir=digest(path), size=len(data))
        chunks = [str(int.from_bytes(data[i:i+32], "little")) for i in range(0, len(data), 32)]
        text += f"""
abbrev {name} : List ℕ
{name} = unchunk {len(data)} [ {", ".join(chunks)} ]

pub check-{name} : bind (decode-unit {name}) encode-unit ≡ ok {name}
check-{name} = refl
"""
    return text, info


def run(primary, store, work):
    require(reviewed(TABLE), "changed source")
    work.mkdir(parents=True)
    units = work/"units"
    compile_units(units, [("core", RATTLE/"rattle/library/core/src/lib.rt"),
                          *((n, BASE/p) for n, p in SOURCES.items())])
    source, inputs = module(units)
    (work/"RoundTrips.antt").write_text(source)
    receipts = json.loads((primary/"manifest.json").read_text())["receipts"]
    env = fingerprint()
    entries = {}
    for kind, data in receipts.items():
        path, reused = prepare(store, kind, data["identity"]["width"], env)
        require(reused == data, "expected the same compiled artifact")
        entries[kind.lower()] = (path, data["identity"])
    manifest = dict(inputs=inputs, receipts=receipts, clients={})
    for mode in ("stock", *MODES):
        active = [] if mode == "stock" else (list(entries.values()) if mode == "staged" else [entries[mode]])
        root = work/f"crates-{mode}"
        project(root, "RoundTrips", primary/f"table-{mode}")
        (root/"src/Lib.antt").write_text(source)
        result = build(root, [f"RoundTrips.check-{n}" for n in SOURCES], active, env)
        require(not (root/"cache/InstrTable.Bind.oantt").exists(), "unexpected pinned proof")
        manifest["clients"][root.name] = result
        stock = manifest["clients"]["crates-stock"]
        require(result["statements"] == stock["statements"] and
                result["modules"] == stock["modules"] + len(active), "changed crate proof graph")
    (work/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--store", type=Path, required=True)
    args = parser.parse_args()
    run(args.primary.resolve(), args.store.resolve(), args.work.resolve())
