"""Replay frozen checker judgments from the Mixie root."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RESULTS = {"accept": (0, "passed"), "type-error": (1, "TypeMismatch:"),
           "malformed": (1, "Parse:"), "resource": (3, "ResourceLimit:")}


def digest(path):
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    files = sorted(path.rglob("*.oantt"))
    if not files:
        raise ValueError(f"No checker artifacts in {path}")
    tree = hashlib.sha256()
    for entry in files:
        tree.update(entry.relative_to(path).as_posix().encode() + b"\0")
        tree.update(hashlib.sha256(entry.read_bytes()).digest())
    return tree.hexdigest()


def check(binary, flags, inputs, verdict, items=None, claims=()):
    command = [binary, *flags, *inputs]
    print(shlex.join(map(str, command)), flush=True)
    proc = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    result = proc.stdout + proc.stderr
    status, marker = RESULTS[verdict]
    if proc.returncode != status or marker not in result:
        raise ValueError(f"Expected {verdict} ({status}), got {proc.returncode}\n{result[-2000:]}")
    if items is not None and not re.search(rf"^checked: {items} items?\b", result, re.M):
        raise ValueError(f"Expected {items} checked items")
    for claim in claims:
        if not re.search(rf'^"{re.escape(claim)}"(?: \{{[^}}]*\}})? : [^\n]*\n'
                         r'-- it rests on [^\n]*; axioms: none$', result, re.M):
            raise ValueError(f"Missing axiom-free judgment for {claim}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checker", default="antt-core")
    parser.add_argument("--workload", action="append", help="select manifest workload(s)")
    parser.add_argument("--certificates", action="store_true", help="also replay the large artifact caches")
    parser.add_argument("--artifact-root", type=Path, default=ROOT,
                        help="base directory for relative artifact paths in the manifest")
    parser.add_argument("--artifact-map", type=Path,
                        help="JSON object mapping manifest input paths to their relocated copies")
    parser.add_argument("--holdout", action="store_true", help="open holdout after freezing candidate builds")
    args = parser.parse_args()
    manifest = HERE / ("holdout-v1.json" if args.holdout else "corpus-v1.json")
    if args.holdout:
        commitment = (HERE / "holdout-v1.sha256").read_text().strip()
        if digest(manifest) != commitment:
            raise ValueError("holdout manifest no longer matches its frozen commitment")
    suites = json.loads(manifest.read_text())
    selected = [s for s in suites if not args.workload or s["id"] in args.workload]
    if args.workload and set(args.workload) != {s["id"] for s in selected}:
        parser.error("unknown workload")
    mapping = json.loads(args.artifact_map.read_text()) if args.artifact_map else {}
    work = ROOT / "out"
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="proof-corpus-", dir=work) as scratch:
        for suite in selected:
            fixture = Path(scratch) / f'{suite["id"]}.core.antt'
            for kernel in ("new", "proved"):
                flags = ["--kernel", kernel]
                controls = suite.get("controls", [])
                for control in controls:
                    fixture.write_text(control["text"], encoding="utf-8")
                    check(args.checker, flags + control.get("flags", []), [fixture],
                          control["verdict"], control.get("items"))
            if args.certificates and "artifact" in suite:
                artifact = suite["artifact"]
                paths = []
                for path, expected in artifact["inputs"].items():
                    source = (args.artifact_root / mapping.get(path, path)).resolve()
                    if digest(source) != expected:
                        raise ValueError(f"Artifact digest changed: {source}")
                    paths.append(source)
                shows = [value for claim in artifact["claims"] for value in ("--show", claim)]
                check(args.checker, artifact["flags"] + shows, paths,
                      "accept", artifact.get("items"), artifact["claims"])
    print(f"Matched frozen checker judgments for {len(selected)} workloads.")


if __name__ == "__main__":
    main()
