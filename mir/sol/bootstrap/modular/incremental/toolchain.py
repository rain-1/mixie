"""Identify the pinned stock AnTT environment without running either binary."""

import hashlib
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
BOOTSTRAP = HERE.parent.parent
PROJECTS = ("abi", "certificate", "composition", "corecalls", "facts", "heap",
            "instrtable", "mirsem", "segcert", "templatelaw5")
NATIVE_AUDIT_FLAGS = ("--allow-native-ext", "nat", "--kernel", "both")


def _canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def _digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _tree(root):
    def files(directory, ancestors):
        resolved = directory.resolve(strict=True)
        if resolved in ancestors:
            raise ValueError(f"cyclic AnTT library mount: {directory}")
        for path in directory.iterdir():
            if path.is_dir():
                yield from files(path, ancestors | {resolved})
            elif path.is_file():
                yield path.relative_to(root).as_posix(), _digest(path)
            else:
                raise ValueError(f"unreadable AnTT library entry: {path}")

    entries = dict(files(root, set()))
    if not entries:
        raise ValueError(f"empty AnTT library: {root}")
    return hashlib.sha256(_canonical(entries)).hexdigest()


def _inventory(bootstrap, resolved_mounts=None):
    tools = {}
    for name in ("antt", "antt-core"):
        executable = shutil.which(name)
        if executable is None:
            raise ValueError(f"missing stock AnTT binary: {name}")
        tools[name] = _digest(Path(executable))

    configs = {}
    mounts = {}
    trees = {}
    for project in PROJECTS:
        path = bootstrap / project / "antt-project.json"
        configs[project] = _digest(path)
        config = json.loads(path.read_text())
        mounts[project] = {}
        for name in ("std", "native"):
            location = (resolved_mounts or config["mounts"])[name]
            mount = (path.parent / location).resolve(strict=True)
            if mount not in trees:
                trees[mount] = _tree(mount)
            mounts[project][name] = trees[mount]

    return dict(schema=1, binaries=tools, project_configs=configs, libraries=mounts,
                scale_pins=_digest(bootstrap / "modular/scale/pins.json"),
                native_audit_flags=list(NATIVE_AUDIT_FLAGS))


def verify(resolved_mounts=None) -> str:
    """Return the reviewed environment's SHA-256 key, or raise ValueError."""
    try:
        expected = json.loads((HERE / "toolchain.json").read_text())
        current = _inventory(BOOTSTRAP, resolved_mounts)
    except (OSError, KeyError, TypeError, RuntimeError) as error:
        raise ValueError(f"unavailable stock AnTT environment: {error}") from error
    if current != expected:
        differing = [name for name in current
                     if not isinstance(expected, dict) or current[name] != expected.get(name)]
        raise ValueError("stock AnTT environment drift: " + (", ".join(differing) or "manifest"))
    return hashlib.sha256(_canonical(current)).hexdigest()
