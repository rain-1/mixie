"""Private content-addressed generated-source storage."""
import hashlib
import json
import os
from pathlib import Path
import tempfile


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _digest(value: object) -> str:
    return _sha(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def key(name: str, graph: dict, static: dict, environment: dict) -> str:
    """Identify a definition with the reviewed inputs that can affect it."""
    resolved = {}
    visiting = set()

    def visit(definition: str, unfold: bool) -> str:
        identity = (definition, unfold)
        if definition in visiting:
            raise ValueError(f"dependency cycle at {definition}")
        if identity in resolved:
            return resolved[identity]
        node = graph[definition]
        visiting.add(definition)
        dependencies = {}
        for dependency, visible_body in node["deps"].items():
            if type(visible_body) is not bool:
                raise ValueError(f"invalid dependency visibility for {dependency}")
            dependencies[dependency] = [visible_body, visit(dependency, unfold and visible_body)]
        visiting.remove(definition)
        parts = [definition, node["interface"], unfold, dependencies]
        if unfold:
            parts.append(node["body"])
        resolved[identity] = _digest(parts)
        return resolved[identity]

    return _digest(["antt-source-v1", visit(name, True), static, environment])


def _validate_digest(value: str) -> None:
    if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("expected a lowercase SHA-256 digest")


def load(root: Path, key: str, expected: str) -> bytes | None:
    """Return bytes only if they match the independent expected source digest."""
    _validate_digest(key)
    _validate_digest(expected)
    try:
        source = (root / key).read_bytes()
    except OSError:
        return None
    return source if _sha(source) == expected else None


def publish(root: Path, key: str, expected: str, source: bytes) -> None:
    """Publish a complete verified source under its identity."""
    _validate_digest(key)
    _validate_digest(expected)
    if _sha(source) != expected:
        raise ValueError("source differs from the reviewed digest")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".source-", dir=root)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(source)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, root / key)
        directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(temporary).unlink(missing_ok=True)
