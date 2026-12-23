"""Interleave A/A controls and waiting-queue timings on tuning artifacts."""
import argparse
import json
import os
from pathlib import Path
import platform
import statistics
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "live"))
from check import ROOT, digest, emit, measure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=ROOT / "out/speed3")
    parser.add_argument("--workload", action="append")
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--artifact-map", type=Path)
    args = parser.parse_args()
    if args.pairs < 2:
        parser.error("--pairs must be at least two")
    manifest = HERE.parent / "corpus/corpus-v1.json"
    tuning = {case["id"]: case["artifact"] for case in json.loads(manifest.read_text())
              if "artifact" in case}
    selected = args.workload or ["self-application", "rolling-proofs"]
    if set(selected) - tuning.keys():
        parser.error("unknown tuning artifact workload")
    mapping = json.loads(args.artifact_map.read_text()) if args.artifact_map else {}
    work = args.work_dir.resolve()
    binaries = {"stock_a": work / "stock", "stock_b": work / "stock",
                "waiting": work / "waiting"}
    emit(kind="inputs", host=platform.platform(), affinity=sorted(os.sched_getaffinity(0)),
         manifest_sha256=digest(manifest),
         patch_sha256=digest(HERE / "waiting.patch"),
         binaries={name: digest(path) for name, path in binaries.items()})

    for workload in selected:
        artifact = tuning[workload]
        flags = list(artifact["flags"])
        flags[flags.index("--kernel") + 1] = "proved"
        flags[flags.index("-j") + 1] = "1"
        flags.extend(value for claim in artifact["claims"] for value in ("--show", claim))
        paths = []
        for path, expected in artifact["inputs"].items():
            source = (ROOT / mapping.get(path, path)).resolve()
            if digest(source) != expected:
                raise ValueError(f"Artifact digest changed: {source}")
            paths.append(source)
        emit(kind="workload", workload=workload, flags=flags, inputs=artifact["inputs"])
        times = []
        identities = set()
        # Rotate all positions every three trials.
        arms = tuple(binaries)
        for pair in range(args.pairs):
            offset = pair % len(arms)
            trial = {}
            for arm in arms[offset:] + arms[:offset]:
                sample = measure(binaries[arm], flags, paths, workload, artifact.get("items"),
                                 artifact["claims"])
                identities.add(sample["judgment_sha256"])
                if len(identities) != 1 or sample["operations"]:
                    raise ValueError(f"{workload}: replay output changed across arms")
                emit(kind="sample", workload=workload, pair=pair, arm=arm, **sample)
                trial[arm] = sample["wall_ns"]
            times.append(trial)
        stock = [trial[arm] for trial in times for arm in ("stock_a", "stock_b")]
        noise = [abs(trial["stock_a"] - trial["stock_b"]) for trial in times]
        paired = [statistics.mean([trial["stock_a"], trial["stock_b"]]) - trial["waiting"]
                  for trial in times]
        emit(kind="summary", workload=workload, stock_median_ns=statistics.median(stock),
             stock_range_ns=[min(stock), max(stock)], aa_median_ns=statistics.median(noise),
             aa_max_ns=max(noise), waiting_median_ns=statistics.median(
                 trial["waiting"] for trial in times), paired_saving_ns=paired,
             paired_median_saving_ns=statistics.median(paired))


if __name__ == "__main__":
    main()
