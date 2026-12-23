"""Replay BTA transfer proofs and reject a join that loses concrete states."""

import json
import os
from pathlib import Path
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
CLAIMS = (
    "join-left", "join-right", "merge-incoming", "merge-existing",
    "entry-sound", "write-sound", "add-sound", "overflow-stops",
    "equal-sound", "branch-sound", "const-sound", "dynamic-sound",
    "static-sound",
)


def replay(directory):
    cache = directory / "cache"
    env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
    subprocess.run(["antt", "check", HERE / "src"], env=env, check=True)
    flags = [arg for claim in CLAIMS for arg in ("--show", f"SolBootstrapFacts.{claim}")]
    report = subprocess.run(
        ["antt-core", "--kernel", "both", "--allow-native-ext", "nat", *flags, cache],
        env=env, check=True, stdout=subprocess.PIPE, text=True,
    ).stdout
    lines = [line for line in report.splitlines() if line.startswith("-- it rests on ")]
    assert len(lines) == len(CLAIMS), report
    assert all(line.endswith("; axioms: none") for line in lines), lines
    print(f"PASS {len(CLAIMS)} AnTT declarations in both kernels, zero axioms", flush=True)


def reject_join(directory):
    src = directory / "mutation" / "src"
    src.mkdir(parents=True)
    project = json.loads((HERE / "antt-project.json").read_text())
    project["mounts"] = {
        name: str((HERE / path).resolve()) for name, path in project["mounts"].items()
    }
    (src.parent / "antt-project.json").write_text(json.dumps(project))
    original = (HERE / "src" / "Lib.antt").read_text()
    clause = "join (known a) dynamic = dynamic"
    assert original.count(clause) == 1
    (src / "Lib.antt").write_text(original.replace(clause, "join (known a) dynamic = known a"))
    report = subprocess.run(
        ["antt", "check", src],
        env=dict(os.environ, ANTT_CACHE_DIR=str(directory / "mutation-cache")),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    assert report.returncode != 0 and "in `join-right`" in report.stdout, report.stdout
    print("PASS join-right rejects retaining a constant on a dynamic incoming edge")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="bootstrap-facts-") as directory:
        replay(Path(directory))
        reject_join(Path(directory))
