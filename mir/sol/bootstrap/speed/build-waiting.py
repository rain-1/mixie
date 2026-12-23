"""Build stock and the inline-first reduction queue in a fresh work directory."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--antt-root", type=Path, default=ROOT.parent / "rattle/antt")
    parser.add_argument("--work-dir", type=Path, default=ROOT / "out/speed3")
    args = parser.parse_args()
    work = args.work_dir.resolve()
    temp = work / "tmp"
    temp.mkdir(parents=True, exist_ok=True)
    source = work / "antt"
    shutil.copytree(args.antt_root, source, ignore=shutil.ignore_patterns(
        "target", ".git", "mathlib", "docs", "bench", "port", "editors",
    ), symlinks=True)
    env = dict(os.environ, TMPDIR=str(temp), CARGO_TARGET_DIR=str(work / "target"))
    for name in ("stock", "waiting"):
        if name == "waiting":
            subprocess.run(["patch", "--batch", "--fuzz=0", "-p1", "-i",
                            HERE / "waiting.patch"], cwd=source, check=True)
        subprocess.run(["cargo", "build", "--release", "--offline", "--locked", "-p", "antt-core"],
                       cwd=source, env=env, check=True)
        shutil.copy2(work / "target/release/antt-core", work / name)


if __name__ == "__main__":
    main()
