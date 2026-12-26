"""Scratch projects and both-kernel replay for this package.

Every `antt` and `antt-core` process is launched by absolute path in an
environment with no executable search directory. Replay scripts do not import
or invoke the solver.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
NATIVE = ["--allow-native-ext", "nat"]
KERNELS = ("proved", "new")


def tool(name):
    found = shutil.which(name)
    if not found:
        sys.exit(f"{name} is not on PATH")
    return str(Path(found).resolve())


def run(command, cwd, cache=None):
    env = {"PATH": "/nonexistent", "HOME": "/nonexistent"}
    if cache:
        env["ANTT_CACHE_DIR"] = str(cache)
    return subprocess.run(command, cwd=cwd, env=env, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def antt(project, cache, target="src"):
    return run([tool("antt"), "check", target], project, cache)


def antt_core(cache, show=(), extra=(), *, kernel="both"):
    flags = [v for name in show for v in ("--show", name)]
    return run([tool("antt-core"), "--kernel", kernel, *NATIVE, "-j", "3", *flags, str(cache),
                *map(str, extra)], HERE)


def audited(report, expected):
    """The replay passed and every shown claim rests on no axiom."""
    rests = [l for l in report.stdout.splitlines() if l.startswith("-- it rests on ")]
    return (report.returncode == 0 and report.stdout.rstrip().endswith("passed")
            and len(rests) == expected and all(l.endswith("; axioms: none") for l in rests))


def mounts():
    config = json.loads((HERE / "antt-project.json").read_text())
    return {name: str((HERE / path).resolve()) for name, path in config["mounts"].items()}


def write_config(destination, name, libraries):
    (destination / "antt-project.json").write_text(json.dumps(
        {"name": name, "mounts": libraries, "native-extensions": ["nat"]}, indent=2) + "\n")


def copy_package(destination):
    """A scratch copy of this package, with absolute library mounts."""
    shutil.copytree(HERE / "src", destination / "src")
    write_config(destination, "SegCert", mounts())
    return destination


def make_project(destination, modules):
    """A project of generated modules that imports this package."""
    source = destination / "src"
    source.mkdir(parents=True)
    for module, text in modules.items():
        (source / f"{module}.antt").write_text(text)
    (source / "Lib.antt").write_text("".join(f"pub mod {module}\n" for module in modules))
    write_config(destination, "Cases", {**mounts(), "SegCert": str(HERE)})
    return destination
