"""Prepare stock and staged InstrTable sources for a scale lifecycle event."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import step


EVENTS = step.STEPS
CLAIMS = tuple(step.CLAIMS)
LAWS = tuple(
    f"InstrTable.Fast{kind}.{law}"
    for kind in step.SIZES
    for law in step.store.CLAIMS[kind]
) + tuple(f"InstrTable.Codec.{law}" for law in step.CODEC)


def prepare(
    root: Path, cache: Path, sources: Path, event: str, staged: bool, *, environment=None,
    direct=False, reducer=None,
) -> tuple[Path, list[str]]:
    """Materialize table sources and report validated generated-source cache hits."""
    table = step.prepare_table(root, event)
    if not staged:
        return table, []

    env = step.environment() if environment is None else environment
    if direct:
        env = dict(env, reduction="direct-v1")
    ids = step.identities(table, env)
    hits = step.generate(root, table, cache, True, ids, sources, direct=direct, reducer=reducer)
    (table / "src/Codec.antt").write_text(step.codec.source(table))
    with (table / "src/Lib.antt").open("a") as out:
        print("pub mod Codec", file=out)
    return table, hits
