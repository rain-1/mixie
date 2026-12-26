"""Validate benchmark evidence against the reviewed workload and schedule."""
import hashlib
import json

if __package__:
    from .verify import EVENTS, MODES, PHASES, PROJECTS, digest, scale, schedule, toolchain
else:
    from verify import EVENTS, MODES, PHASES, PROJECTS, digest, scale, schedule, toolchain
from modular.incremental.bench import ROUNDS


def _matches(actual, expected):
    return type(actual) is type(expected) and actual == expected


def validate(rows, modes=MODES, cores=tuple(range(len(MODES))), *, rounds=ROUNDS) -> None:
    """Raise ValueError if any of the ordered trace rows is invalid."""
    try:
        rows = list(rows)
    except TypeError as error:
        raise ValueError("expected an iterable of trace rows") from error
    total = rounds * len(modes) * len(EVENTS)
    if len(rows) != total:
        raise ValueError(f"expected {total} rows, got {len(rows)}")

    manifest = json.loads((scale.HERE / "pins.json").read_text())
    if manifest["protocol"] != digest(scale.HERE / "PROTOCOL.md"):
        raise ValueError("scale protocol drift")
    tool_manifest = json.loads((toolchain.HERE / "toolchain.json").read_text())
    if tool_manifest["scale_pins"] != digest(scale.HERE / "pins.json"):
        raise ValueError("toolchain scale pins drift")
    identity = hashlib.sha256(toolchain._canonical(tool_manifest)).hexdigest()

    records = iter(rows)
    for index in range(rounds):
        for slot, mode in enumerate(modes):
            staged = mode in ("staged", "fast", "direct")
            incremental = mode in ("inc", "ii", "fast", "direct")
            previous = set()
            for event in EVENTS:
                row = next(records)
                label = f"round {index} {mode} {event}"
                if not isinstance(row, dict):
                    raise ValueError(f"{label}: expected a row object")
                pins = manifest["graphs"][scale.label("staged" if staged else "a", event)]
                files = pins["files"]["joint"]
                hits = [name for name, value in files.items() if value in previous]
                expected = dict(
                    round=index, cpu=cores[(slot + index) % len(cores)], mode=mode, event=event,
                    identity=identity if incremental else None, kernels=["new", "proved"],
                    hits=scale.HITS[event] if staged else [],
                    roots=schedule.plan(files, hits) if incremental else list(PROJECTS),
                    restored=len(hits), **scale.fields(pins),
                )
                for name, value in expected.items():
                    if name not in row or not _matches(row[name], value):
                        raise ValueError(f"{label}: invalid {name}")
                for name in ("cpu_ns", "wall_ns", "rss_kib"):
                    if type(row.get(name)) is not int or row[name] <= 0:
                        raise ValueError(f"{label}: invalid {name}")
                phases = row.get("phases")
                if (not isinstance(phases, dict) or set(phases) != {*PHASES, "other"}
                        or any(type(value) is not int or value < 0 for value in phases.values())
                        or sum(phases.values()) != row["cpu_ns"]):
                    raise ValueError(f"{label}: invalid phase CPU accounting")
                if not incremental and (phases["restore"] or phases["publish"]):
                    raise ValueError(f"{label}: object-cache CPU on a legacy arm")
                if incremental:
                    previous.update(files.values())
