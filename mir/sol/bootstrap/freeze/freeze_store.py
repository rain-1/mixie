"""Write-once bootstrap artifacts with ordered provenance commitments."""

import hashlib
import json
import re
import struct
import tempfile
from pathlib import Path


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _validate_name(name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_]+", name):
        raise ValueError(f"invalid artifact name: {name!r}")


class Store:
    """An open writer or an independent reader of a sealed directory."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self._manifest = self.path / "manifest.json"
        self._sealed = self._manifest.exists()
        self._manifest_bytes = self._manifest.read_bytes() if self._sealed else None
        self._entries = {}
        if self._sealed:
            document = json.loads(self._manifest_bytes)
            if set(document) != {"version", "artifacts"} or document["version"] != 1:
                raise ValueError("invalid freeze manifest")
            self._entries = document["artifacts"]
            self._verify_all()

    def _write_once(self, path, data):
        with tempfile.NamedTemporaryFile(dir=self.path) as temporary:
            temporary.write(data)
            temporary.flush()
            path.hardlink_to(temporary.name)

    def put(self, name: str, words: list[int], parents: tuple[str, ...] = ()) -> None:
        _validate_name(name)
        if self._sealed or self._manifest.exists():
            raise ValueError("freeze store is sealed")
        if name in self._entries:
            raise FileExistsError(name)
        verified = {}
        parent_commitments = []
        for parent in parents:
            self._verify(parent, verified, set())
            parent_commitments.append([parent, self._entries[parent]["commitment"]])
        data = struct.pack(f"<{len(words)}Q", *words)
        record = {
            "name": name,
            "words": len(words),
            "bytes": len(data),
            "sha256": _digest(data),
            "parents": parent_commitments,
        }
        self._write_once(self.path / name, data)
        self._entries[name] = {**record, "commitment": _digest(_canonical(record))}

    def _verify(self, name, verified, visiting):
        _validate_name(name)
        if name in verified:
            return verified[name]
        if name in visiting:
            raise ValueError(f"cycle in freeze provenance at {name}")
        entry = self._entries[name]
        record = {key: value for key, value in entry.items() if key != "commitment"}
        if (
            set(record) != {"name", "words", "bytes", "sha256", "parents"}
            or record["name"] != name
            or entry.get("commitment") != _digest(_canonical(record))
        ):
            raise ValueError(f"invalid freeze commitment for {name}")
        visiting.add(name)
        for parent, commitment in record["parents"]:
            self._verify(parent, verified, visiting)
            if self._entries[parent]["commitment"] != commitment:
                raise ValueError(f"parent commitment mismatch for {name}: {parent}")
        visiting.remove(name)
        data = (self.path / name).read_bytes()
        if (
            type(record["words"]) is not int
            or type(record["bytes"]) is not int
            or len(data) != record["bytes"]
            or len(data) != 8 * record["words"]
            or _digest(data) != record["sha256"]
        ):
            raise ValueError(f"frozen artifact mismatch for {name}")
        verified[name] = data
        return data

    def _verify_all(self):
        verified = {}
        for name in self._entries:
            self._verify(name, verified, set())
        if self._manifest_bytes is not None and self._manifest_bytes != self._encode():
            raise ValueError("invalid freeze manifest encoding")

    def _encode(self):
        return _canonical({"version": 1, "artifacts": self._entries}) + b"\n"

    def get(self, name: str) -> list[int]:
        if self._sealed and self._manifest.read_bytes() != self._manifest_bytes:
            raise ValueError("freeze manifest changed since opening")
        data = self._verify(name, {}, set())
        return [word for (word,) in struct.iter_unpack("<Q", data)]

    def seal(self) -> None:
        if self._sealed:
            raise ValueError("freeze store is sealed")
        self._verify_all()
        encoded = self._encode()
        self._write_once(self._manifest, encoded)
        self._manifest_bytes = encoded
        self._sealed = True
