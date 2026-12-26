"""Verify retained staged proof graphs against the reviewed scale pins."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / name) for name in ("scale", "incremental")]
import workload as scale
import reporting

ARMS = ("fast", "direct")
GENERATED = ("FastOffsets.antt", "FastTake.antt", "Codec.antt")


def verify(case, expected):
    objects = scale.objects(case / "cache")
    projects = {
        name: case / "table" if name == "instrtable" else case / "clients" / name
        for name in scale.PROJECTS
    }
    sources = {name: scale.deep.source_key(path) for name, path in projects.items()}
    generated = {
        name: scale.digest(projects["instrtable"] / "src" / name)
        for name in GENERATED
    }
    # The pinned InstrTable source tree digest includes these generated files.
    log = case / "joint-audit.log"
    public, laws, items = reporting.read(log, scale.NAMES, list(scale.stage.LAWS), len(objects))
    actual = dict(
        files={"joint": objects}, sources=sources,
        counts={"joint": items}, statements=scale.key(public), laws=scale.key(laws),
        claims=len(public), law_count=len(laws),
    )
    for field in actual:
        scale.require(actual[field] == expected[field], f"{case}: changed {field}")
    return dict(**scale.fields(actual), kernels=["new", "proved"], generated=generated)


def run(data):
    path = scale.HERE / "pins.json"
    manifest = json.loads(path.read_text())
    scale.require(manifest["protocol"] == scale.digest(scale.HERE / "PROTOCOL.md"),
                  "scale protocol drift")
    groups = {}
    case_count = 0
    for trial in range(4):
        for arm in ARMS:
            for event in scale.EVENTS:
                label = scale.label("staged", event)
                case = Path(str(trial), arm, event)
                evidence = verify(data / case, manifest["graphs"][label])
                group = groups.setdefault(label, {"evidence": evidence, "cases": []})
                scale.require(group["evidence"] == evidence, f"{case}: inconsistent evidence")
                group["cases"].append(case.as_posix())
                case_count += 1
    return {"scale_pins": scale.digest(path), "case_count": case_count, "groups": groups}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="directory with trials 0 through 3")
    args = parser.parse_args()
    print(json.dumps(run(args.data), indent=2, sort_keys=True))
