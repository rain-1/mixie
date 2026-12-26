"""Validate the exact set and byte identities of cached AnTT objects."""

import hashlib
import os
from pathlib import Path
import re
import stat


def _validate(objects: dict[str, str]) -> None:
    if not isinstance(objects, dict) or not objects:
        raise ValueError("expected a nonempty object manifest")
    for name, digest in objects.items():
        if (
            not isinstance(name, str)
            or not name.endswith(".oantt")
            or name == ".oantt"
            or "/" in name
            or "\0" in name
        ):
            raise ValueError(f"invalid object filename: {name!r}")
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise ValueError(f"invalid SHA-256 for {name!r}")


def union(manifests: dict[str, dict[str, str]]) -> dict[str, str]:
    """Merge project manifests, allowing identical claims for shared objects."""
    if not isinstance(manifests, dict) or not manifests:
        raise ValueError("expected nonempty project manifests")
    merged = {}
    owners = {}
    for project, objects in manifests.items():
        if not isinstance(project, str) or not project.strip() or "\0" in project:
            raise ValueError(f"invalid project name: {project!r}")
        _validate(objects)
        for name, digest in objects.items():
            if name in merged and merged[name] != digest:
                raise ValueError(f"conflicting object {name!r} in {owners[name]!r} and {project!r}")
            merged[name] = digest
            owners.setdefault(name, project)
    return merged


def check(cache: Path, expected: dict[str, str]) -> None:
    """Require the manifest to describe all flat AnTT object files in cache."""
    _validate(expected)
    if not stat.S_ISDIR(cache.lstat().st_mode):
        raise ValueError(f"cache is not a directory: {cache}")
    entries = {}
    for entry in cache.iterdir():
        mode = entry.lstat().st_mode
        if stat.S_ISLNK(mode):
            raise ValueError(f"symlink in cache: {entry.name!r}")
        if entry.name.endswith(".oantt"):
            if not stat.S_ISREG(mode):
                raise ValueError(f"object is not a regular file: {entry.name!r}")
            entries[entry.name] = entry
    missing = expected.keys() - entries.keys()
    extra = entries.keys() - expected.keys()
    if missing or extra:
        raise ValueError(f"cache object set differs: missing {sorted(missing)!r}, extra {sorted(extra)!r}")
    for name, entry in entries.items():
        fd = os.open(entry, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError(f"object is not a regular file: {name!r}")
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected[name]:
            raise ValueError(f"object SHA-256 differs: {name!r}")
