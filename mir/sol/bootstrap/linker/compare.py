"""Rotate stock, direct and S1-linked checkers on the frozen self-application replay."""
import json
import os
from pathlib import Path
import statistics
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "live"))
from check import ROOT, measure, emit, digest


def main():
    directory = Path((ROOT / "out/sw3/linked.txt").read_text().strip())
    binaries = {"stock": directory / "stock", "generated": directory / "candidate",
                "direct": ROOT / "out/direct/antt-core"}
    manifest = json.loads((HERE.parent / "corpus/corpus-v1.json").read_text())
    artifact = next(row["artifact"] for row in manifest if row["id"] == "self-application")
    paths = []
    for path, expected in artifact["inputs"].items():
        if digest(ROOT / path) != expected:
            raise ValueError(f"changed input: {path}")
        paths.append(ROOT / path)
    flags = list(artifact["flags"])
    flags[flags.index("--kernel") + 1] = "proved"
    flags[flags.index("-j") + 1] = "1"
    flags.extend(value for claim in artifact["claims"] for value in ("--show", claim))
    emit(kind="inputs", affinity=sorted(os.sched_getaffinity(0)), flags=flags,
         inputs=artifact["inputs"], plan=digest(ROOT / "out/sw3/edits.json"),
         binaries={name: [digest(path), path.stat().st_size] for name, path in binaries.items()})
    identities = set()
    times = {key: [] for key in binaries}
    arms = list(times)
    for i in range(3):
        for name in arms[i:] + arms[:i]:
            result = measure(binaries[name], flags, paths, "self-application",
                             artifact["items"], artifact["claims"])
            identities.add(result["judgment_sha256"])
            if len(identities) != 1:
                raise ValueError("checker judgment changed")
            times[name].append(result["wall_ns"])
            emit(kind="sample", trial=i, arm=name, **result)
    emit(kind="summary", medians_ns={key: statistics.median(v) for key, v in times.items()},
         ranges_ns={key: [min(v), max(v)] for key, v in times.items()})


if __name__ == "__main__":
    main()
