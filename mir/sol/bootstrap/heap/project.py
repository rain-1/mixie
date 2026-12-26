"""Scratch AnTT projects and both-kernel replay for this package."""
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
MIRSEM = HERE.parent / "mirsem"
sys.path.append(str(HERE.parent / "instrtable"))

from common import antt, antt_core, audited  # noqa: E402,F401


def mounts():
    """The package's library mounts, made absolute."""
    config = json.loads((HERE / "antt-project.json").read_text())
    return {name: str((HERE / path).resolve()) for name, path in config["mounts"].items()}


def write_config(destination, name, libraries):
    (destination / "antt-project.json").write_text(json.dumps(
        {"name": name, "mounts": libraries, "native-extensions": ["nat"]}, indent=2) + "\n")


def make_project(destination, modules, name="Cases", heap=HERE):
    """A project of generated modules that imports this package."""
    source = destination / "src"
    source.mkdir(parents=True)
    for module, text in modules.items():
        (source / f"{module}.antt").write_text(text)
    (source / "Lib.antt").write_text("".join(f"pub mod {module}\n" for module in modules))
    write_config(destination, name, {**mounts(), "Heap": str(heap)})
    return destination


def copy_package(destination):
    """A scratch copy of this package, with absolute library mounts."""
    shutil.copytree(HERE / "src", destination / "src")
    write_config(destination, "Heap", mounts())
    return destination
