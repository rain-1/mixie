"""Shared process helpers for check.py and controls.py."""
import json
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
NATIVE = ["--allow-native-ext", "nat"]


def antt(project, cache):
    """Elaborate and kernel-check a project into `cache`."""
    env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
    return subprocess.run(["antt", "check", "src"], cwd=project, env=env, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def antt_core(cache, show=()):
    """Replay the cached artifacts in both stock kernels."""
    flags = [v for name in show for v in ("--show", name)]
    return subprocess.run(["antt-core", "--kernel", "both", *NATIVE, "-j", "3", *flags, str(cache)],
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def audited(report, expected):
    """True when both kernels passed and every shown claim rests on no axiom."""
    rests = [line for line in report.stdout.splitlines() if line.startswith("-- it rests on ")]
    return (report.returncode == 0 and report.stdout.rstrip().endswith("passed")
            and len(rests) == expected and all(line.endswith("; axioms: none") for line in rests))


def copy_project(destination):
    """A scratch copy of the package, with absolute library mounts."""
    shutil.copytree(HERE / "src", destination / "src")
    config = json.loads((HERE / "antt-project.json").read_text())
    config["mounts"] = {k: str((HERE / v).resolve()) for k, v in config["mounts"].items()}
    (destination / "antt-project.json").write_text(json.dumps(config, indent=2) + "\n")
    return destination
