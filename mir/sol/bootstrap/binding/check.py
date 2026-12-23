"""Record and replay the S0 → S1 → S2 bootstrap evidence."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

HERE = Path(__file__).resolve().parent
BOOTSTRAP = HERE.parent
sys.path.insert(0, str(BOOTSTRAP / "selfapply"))

from compile import COMPILER, OUT, RATTLE, ROOT
from graph import Graph, image, pack, unpack
from stages import native, request

ENTRY = "optimizer::specialize"
UNITS = ("core", "analysis", "emitter", "optimizer")
FIXED = POLICY = 1
FUEL = 100000
MANIFEST = OUT / "stage-manifest.json"


def identify(blob):
    return {"size_bytes": len(blob), "sha256": sha256(blob).hexdigest()}


def same(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label} mismatch")


def inputs():
    source_paths = [
        HERE / "check.py",
        BOOTSTRAP / "bta/analysis.rt",
        BOOTSTRAP / "emitter/emit.rt",
        BOOTSTRAP / "emitter/rewrite.rt",
        BOOTSTRAP / "linked/importer.py",
        BOOTSTRAP / "linked/schema.py",
        BOOTSTRAP / "lowering/machine.py",
        *(BOOTSTRAP / "selfapply" / name for name in (
            "build.sh", "compile.py", "driver.rt", "graph.py", "optimizer.rt", "stages.py"
        )),
    ]
    library = RATTLE / "rattle/library"
    build_rattle = ROOT.parent / "rattle/rattle"
    return {
        "mixie": {str(p.relative_to(ROOT)): identify(p.read_bytes()) for p in source_paths},
        "rattle_mir_core": tree(library / "core"),
        "rattle_native_library": tree(build_rattle / "library"),
        "rattle_native_steps": identify((build_rattle / "bootstrap/steps.sh").read_bytes()),
    }


def tree(directory):
    if not directory.is_dir():
        raise ValueError(f"missing source tree: {directory}")
    files = {p.relative_to(directory).as_posix(): identify(p.read_bytes())
             for p in directory.rglob("*") if p.is_file()}
    listing = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    return {"file_count": len(files), "listing_sha256": sha256(listing).hexdigest()}


def inspect():
    paths = [OUT / f"{unit}.mir" for unit in UNITS]
    mir = {p.name: p.read_bytes() for p in paths}
    revisions = {data.split(b"\n", 1)[0].decode("ascii") for data in mir.values()}
    if len(revisions) != 1:
        raise ValueError("mixed MIR compiler revisions")
    stages = {f"s{i}.bin": (OUT / f"s{i}.bin").read_bytes() for i in range(3)}
    evidence = {
        "format": 1,
        "compiler": {"mir_header": revisions.pop(), "executable": identify(COMPILER.read_bytes())},
        "sources": inputs(),
        "commands": {
            "build": ["python3", "-B", "mir/sol/bootstrap/selfapply/compile.py"],
            "stages": ["python3", "-B", "mir/sol/bootstrap/selfapply/stages.py"],
            "native": ["out/sw3/driver"],
            "interpreted": "Graph(S1).invoke(request(S0))",
        },
        "parameters": {"entry": ENTRY, "units": list(UNITS), "policy": POLICY,
                       "fixed": FIXED, "fuel": FUEL},
        "artifacts": {
            **{name: identify(data) for name, data in mir.items()},
            **{f"{unit}.rti": identify((OUT / f"{unit}.rti").read_bytes()) for unit in UNITS},
            "driver": identify((OUT / "driver").read_bytes()),
            **{name: identify(data) for name, data in stages.items()},
        },
    }
    return paths, stages, evidence


def replay(paths, stages):
    source = image(paths, ENTRY)
    same("S0 linked image", pack(source), stages["s0.bin"])
    packet = request(source, fixed=FIXED, fuel=FUEL)
    result = native(packet, policy=POLICY)
    first = Graph(unpack(stages["s1.bin"]))
    second = Graph(unpack(stages["s2.bin"]))
    if first.fixed != FIXED or second.fixed != FIXED or not first.folds or not first.pruned:
        raise ValueError("missing self-specialization")
    edges = {}
    for name, producer, (status, words) in (
        ("s1.bin", "driver", result),
        ("s2.bin", "s1.bin", first.invoke(packet)),
    ):
        same(f"{name} status", status, 0)
        same(f"{name} output cursor", len(words), len(source))
        same(f"{name} output bytes", pack(words), stages[name])
        edges[name] = {
            "producer": producer,
            "graph_input": "s0.bin",
            "request": identify(pack([POLICY, *packet] if producer == "driver" else packet)),
            "status": status,
            "cursor_words": len(words),
        }
    same("S2 byte stability", stages["s2.bin"], stages["s1.bin"])
    return edges


def verify(expected, observed, stages):
    for name, blob in stages.items():
        same(name, identify(blob), expected["artifacts"][name])
    same("manifest", observed, expected)


def negative_controls(expected, stages):
    def rejected(label, candidate, files):
        try:
            verify(expected, candidate, files)
        except ValueError:
            return
        raise ValueError(f"accepted negative control: {label}")

    rejected("S0 substituted for S1", expected, {**stages, "s1.bin": stages["s0.bin"]})
    rejected("S2 substituted for S0", expected, {**stages, "s0.bin": stages["s2.bin"]})
    for name in stages:
        blob = stages[name]
        rejected(f"stale {name}", expected, {**stages, name: blob[:-1] + bytes([blob[-1] ^ 1])})
    swapped = deepcopy(expected)
    swapped["edges"]["s1.bin"], swapped["edges"]["s2.bin"] = (
        swapped["edges"]["s2.bin"], swapped["edges"]["s1.bin"]
    )
    rejected("S1/S2 producer swap", swapped, stages)
    for field in ("policy", "fixed", "fuel"):
        changed = deepcopy(expected)
        changed["parameters"][field] += 1
        rejected(field, changed, stages)
    changed = deepcopy(expected)
    changed["edges"]["s2.bin"]["cursor_words"] -= 1
    rejected("S2 cursor", changed, stages)
    changed = deepcopy(expected)
    changed["compiler"]["mir_header"] += " stale"
    rejected("stale compiler revision", changed, stages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="explicitly replace the saved baseline")
    args = parser.parse_args()
    paths, stages, observed = inspect()
    if not args.record:
        expected = json.loads(MANIFEST.read_text())
        verify({key: value for key, value in expected.items() if key != "edges"}, observed, stages)
    observed["edges"] = replay(paths, stages)
    same("inputs during replay", inspect()[2],
         {key: value for key, value in observed.items() if key != "edges"})
    if not args.record:
        verify(expected, observed, stages)
    negative_controls(observed, stages)
    if args.record:
        with NamedTemporaryFile("w", dir=OUT, delete=False) as handle:
            json.dump(observed, handle, indent=2, sort_keys=True)
            handle.write("\n")
        Path(handle.name).replace(MANIFEST)
    print(f"S0/S1/S2 replay and negative controls passed ({MANIFEST.relative_to(ROOT)})")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"stage binding: {error}") from error
