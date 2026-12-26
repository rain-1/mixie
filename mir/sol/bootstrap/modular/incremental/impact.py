"""Determine project-level invalidation for the prepared stock scale workload."""
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "scale"))
from workload import PROJECTS
from definitions import MOUNTS
from store import digest, key


def source_key(project: Path) -> str:
    """Hash the live AnTT tree with the same encoding as scale.deep.source_key."""
    source = project / "src"
    if project.absolute() != project.resolve() or source.is_symlink() or not source.is_dir():
        raise ValueError(f"invalid project source directory: {source}")

    sources = {}
    for path in source.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"symlink in project source: {path}")
        if path.is_dir() and path.suffix != ".antt":
            continue
        if not path.is_file() or path.suffix != ".antt":
            raise ValueError(f"unsupported source entry: {path}")
        sources[path.relative_to(source).as_posix()] = digest(path)
    return key(sources)


def unique_fields(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"duplicate configuration field: {name}")
        result[name] = value
    return result


def read_config(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"invalid project configuration: {path}")
    return json.loads(path.read_text(), object_pairs_hook=unique_fields)


def affected(projects: dict[str, Path], original: dict[str, str]) -> list[str]:
    """Return edited roots and their mount consumers in workload order."""
    if set(projects) != set(PROJECTS) or set(original) != set(PROJECTS):
        raise ValueError("expected exactly the stock scale projects and source hashes")
    if any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
           for value in original.values()):
        raise ValueError("invalid original project source hash")

    paths = {}
    for name in PROJECTS:
        path = projects[name].absolute()
        if path != path.resolve() or not path.is_dir():
            raise ValueError(f"invalid prepared project path: {path}")
        if any(path == other or path in other.parents or other in path.parents
               for other in paths.values()):
            raise ValueError(f"overlapping prepared project path: {path}")
        paths[name] = path

    names = {path: name for name, path in paths.items()}
    dependencies = {}
    dirty = set()
    for name, path in paths.items():
        expected = read_config(BASE / name / "antt-project.json")
        expected["mounts"] = {
            mount: MOUNTS[mount] if mount in MOUNTS else str(paths[mount.lower()])
            for mount in expected["mounts"]
        }
        live = read_config(path / "antt-project.json")
        if live != expected:
            raise ValueError(f"incompatible configuration or mounts: {path}")

        dependencies[name] = {
            names[Path(target)] for mount, target in live["mounts"].items()
            if mount not in MOUNTS
        }
        if source_key(path) != original[name]:
            dirty.add(name)

    while True:
        consumers = {name for name, mounts in dependencies.items() if mounts & dirty}
        if consumers <= dirty:
            return [name for name in PROJECTS if name in dirty]
        dirty.update(consumers)
