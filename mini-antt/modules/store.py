"""Local artifact cache for a trusted, private directory on a POSIX filesystem."""

import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from contextlib import contextmanager


_KEY = re.compile(r"[0-9a-f]{64}")
_MAGIC = b"mixie-module-cache-v1\n"
_HEADER_SIZE = len(_MAGIC) + 32 + 32
_PENDING = ".pending"


def artifact_key(
    name: str, source: str, dependencies: list[str], compiler: str, environment: str
) -> str:
    fields = [1, name, source, dependencies, compiler, environment]
    encoded = json.dumps(fields, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


class Store:
    """Evict the oldest writes first, counting on-disk bytes including headers.

    Instances sharing a directory should use the same quotas. The lock file
    is excluded from quota. A write stages at most one additional entry in
    the directory; the next writer removes any stage left by interruption.
    """

    def __init__(
        self, root: Path, max_bytes: int = 64 * 1024 * 1024, max_entries: int = 1024
    ):
        if any(type(limit) is not int or limit < 0 for limit in (max_bytes, max_entries)):
            raise ValueError("cache limits must be nonnegative integers")
        self.root = Path(root)
        self.max_bytes = max_bytes
        self.max_entries = max_entries

    def _entry(self, key: str) -> Path:
        if not isinstance(key, str) or _KEY.fullmatch(key) is None:
            raise ValueError("artifact key must be 64 lowercase hexadecimal characters")
        return self.root / key

    @contextmanager
    def _lock(self, mode: int):
        fd = os.open(self.root / ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "rb") as lock:
            fcntl.flock(lock, mode)
            yield

    def get(self, key: str) -> bytes | None:
        path = self._entry(key)
        if not self.max_entries:
            return None
        try:
            with self._lock(fcntl.LOCK_SH):
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                with os.fdopen(fd, "rb") as entry:
                    info = os.fstat(entry.fileno())
                    if not stat.S_ISREG(info.st_mode):
                        return None
                    if not _HEADER_SIZE <= info.st_size <= self.max_bytes:
                        return None
                    header = entry.read(_HEADER_SIZE)
                    prefix = _MAGIC + bytes.fromhex(key)
                    if len(header) != _HEADER_SIZE or not header.startswith(prefix):
                        return None
                    data = entry.read(info.st_size - _HEADER_SIZE + 1)
                    if len(data) != info.st_size - _HEADER_SIZE:
                        return None
                    if hashlib.sha256(data).digest() == header[len(prefix):]:
                        return data
        except OSError:
            pass
        return None

    def put(self, key: str, data: bytes) -> bool:
        path = self._entry(key)
        if not isinstance(data, bytes):
            raise TypeError("artifact data must be bytes")
        size = len(data) + _HEADER_SIZE
        if not self.max_entries or size > self.max_bytes:
            return False
        try:
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            with self._lock(fcntl.LOCK_EX):
                pending = self.root / _PENDING
                pending.unlink(missing_ok=True)
                entries = []
                for item in self.root.iterdir():
                    if item != path and _KEY.fullmatch(item.name):
                        info = item.lstat()
                        if stat.S_ISREG(info.st_mode):
                            entries.append((info.st_mtime_ns, item.name, info.st_size))

                try:
                    fd = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                    with os.fdopen(fd, "wb") as file:
                        file.write(_MAGIC + bytes.fromhex(key) + hashlib.sha256(data).digest())
                        file.write(data)
                        file.flush()
                        os.fsync(file.fileno())

                    count = len(entries) + 1
                    total = sum(entry[2] for entry in entries) + size
                    for _, old_key, old_size in sorted(entries):
                        if count <= self.max_entries and total <= self.max_bytes:
                            break
                        (self.root / old_key).unlink()
                        count -= 1
                        total -= old_size
                    os.replace(pending, path)
                finally:
                    pending.unlink(missing_ok=True)
        except OSError:
            return False
        return True
