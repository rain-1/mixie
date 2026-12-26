"""Persistent byte storage for verified AnTT objects."""

import errno
import hashlib
import os
from pathlib import Path
import re
import stat
import tempfile

from modular.scale import guard


def blob(store: Path, digest: str) -> Path:
    """Return the path for a lowercase SHA-256 identity."""
    if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        raise ValueError(f"invalid SHA-256: {digest!r}")
    return store / digest


def _directory(path: Path) -> None:
    if not stat.S_ISDIR(path.lstat().st_mode):
        raise ValueError(f"not a directory: {path}")


def _copy_verified(source: Path, target: Path, digest: str, *, durable=False) -> bool:
    """Stage bytes, removing the staged file on an identity mismatch."""
    try:
        fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        if error.errno in (errno.ENOENT, errno.ELOOP, errno.ENOTDIR, errno.ENXIO):
            return False
        raise
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            return False
        actual = hashlib.sha256()
        with target.open("xb") as output:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                actual.update(chunk)
                output.write(chunk)
            if actual.hexdigest() == digest:
                if durable:
                    output.flush()
                    os.fsync(output.fileno())
                return True
        target.unlink()
        return False


def restore(store: Path, cache: Path, expected: dict[str, str]) -> list[str]:
    """Copy matching verified objects into a fresh cache and return their names."""
    guard._validate(expected)
    cache.mkdir(parents=True, exist_ok=True)
    _directory(cache)
    if any(cache.iterdir()):
        raise ValueError(f"cache is not empty: {cache}")
    try:
        _directory(store)
    except FileNotFoundError:
        return []
    hits = []
    with tempfile.TemporaryDirectory(prefix=".restore-", dir=cache) as staging:
        staged = Path(staging) / "object"
        for name, digest in sorted(expected.items()):
            if _copy_verified(blob(store, digest), staged, digest):
                staged.replace(cache / name)
                hits.append(name)
    return hits


def publish(store: Path, cache: Path, expected: dict[str, str], *, restored=()) -> None:
    """Verify all cache objects, then atomically replace each addressed blob."""
    guard.check(cache, expected)
    pending = expected.keys() - set(restored)
    if not pending:
        return
    store.mkdir(parents=True, exist_ok=True)
    _directory(store)
    with tempfile.TemporaryDirectory(prefix=".publish-", dir=store) as staging:
        staged = {}
        for name in sorted(pending):
            digest = expected[name]
            copy = Path(staging) / name
            if not _copy_verified(cache / name, copy, digest, durable=True):
                raise ValueError(f"cache object changed during publish: {name!r}")
            staged[digest] = copy
        for digest, copy in staged.items():
            copy.replace(blob(store, digest))
        fd = os.open(store, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
