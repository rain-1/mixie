"""Compare a fresh ABI proof edit with and without guarded object reuse."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("live", type=Path)
    parser.add_argument("seed", type=Path, help="stock live store")
    parser.add_argument("scratch", type=Path, help="fresh scratch directory")
    args = parser.parse_args()
    live = args.live.resolve()
    base = live.parents[2]
    scratch = args.scratch.resolve()
    scratch.mkdir()
    sources = scratch / "sources"
    layout = json.loads(live.with_name("layout.json").read_text())
    for name in layout:
        project = sources / name
        shutil.copytree(base / name / "src", project / "src", symlinks=True)
        shutil.copyfile(base / name / "antt-project.json", project / "antt-project.json")

    proof = sources / "abi/src/Lib.antt"
    original = proof.read_text()
    stock_line = "load-address start len index fits inside = omega"
    require(original.count(stock_line) == 1, "stock ABI proof changed")
    proof.write_text(original.replace(stock_line, stock_line.replace("omega", "(omega)")))
    shutil.copytree(args.seed, scratch / "warm-store")

    def run(label, store):
        result = subprocess.run(
            [sys.executable, "-B", str(live), "--sources", str(sources),
             "--store", str(scratch / store), "--work", str(scratch / label)],
            capture_output=True, text=True,
        )
        (scratch / f"{label}.stderr").write_text(result.stderr)
        require(result.returncode == 0, f"{label} failed; see {label}.stderr")
        return json.loads(result.stdout)

    warm = run("warm", "warm-store")
    clean = run("clean", "clean-store")
    require(warm["restored"] > 0 and clean["restored"] == 0, "missing warm/cold distinction")
    require(warm["affected"] == clean["affected"] and "abi" in warm["affected"],
            "ABI invalidation missing")
    require(set(warm["roots"]) < set(clean["roots"]) == set(layout), "unexpected root schedule")
    for field in ("identity", "reference", "modules", "items", "statements",
                  "objects", "claims", "kernels", "sources"):
        require(warm[field] == clean[field], f"warm/clean mismatch in {field}")
    require(warm["claims"] == 24 and warm["kernels"] == ["new", "proved"],
            "missing kernel or public claims")

    proof.write_text(original.replace(stock_line, stock_line.replace("omega", "inside")))
    rejected = subprocess.run(
        [sys.executable, "-B", str(live), "--sources", str(sources),
         "--store", str(scratch / "warm-store"), "--work", str(scratch / "false")],
        capture_output=True, text=True,
    )
    (scratch / "false.stderr").write_text(rejected.stderr)
    require(rejected.returncode != 0 and "TypeMismatch: in `load-address`" in rejected.stderr,
            "invalid ABI proof did not fail type checking; see false.stderr")
    print(json.dumps({"warm": warm, "clean": clean, "invalid_exit": rejected.returncode},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
