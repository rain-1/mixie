"""Measure staged InstrTable preparation with real probes and private caches."""
import argparse
from collections import Counter
from functools import wraps
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scale"))
from workload import HITS, stage

step = stage.step
cpu_ns = step.store.cpu_ns


def measure_event(base, event):
    times, calls = Counter(), Counter()

    def instrument(module, name, phase):
        original = getattr(module, name)

        @wraps(original)
        def timed(*args, **kwargs):
            calls[phase] += 1
            start = cpu_ns()
            try:
                return original(*args, **kwargs)
            finally:
                times[phase] += cpu_ns() - start

        setattr(module, name, timed)

    phases = [
        (step, "prepare_table", "table_sources"),
        (step, "environment", "environment_fingerprint"),
        (step, "identities", "identities"),
        (step.artifacts, "load", "artifact_lookup"),
        (step.artifacts, "publish", "artifact_publish"),
        (step, "parser", "probe_take"),
        (step, "offsets", "probe_offsets"),
        (step, "seed", "probe_cache_seed"),
        (step.codec, "source", "codec_source"),
    ]
    for module, name, phase in phases:
        instrument(module, name, phase)
    root = base / event
    root.mkdir()
    cache = base / "cache"

    start = cpu_ns()
    table, hits = stage.prepare(root, cache, base / "sources", event, True)
    total = cpu_ns() - start
    hits.sort()
    misses = set(step.SIZES) - set(hits)
    expected_counts = dict(table_sources=1, environment_fingerprint=1, identities=1,
                           artifact_lookup=2, artifact_publish=len(misses),
                           probe_take=int("Take" in misses),
                           probe_offsets=int("Offsets" in misses),
                           probe_cache_seed=2 * len(misses), codec_source=1)
    if hits != HITS[event] or calls != Counter(expected_counts):
        raise RuntimeError(f"unexpected stage behavior for {event}: {hits}, {calls}")
    other = total - sum(times.values())
    if other < 0:
        raise RuntimeError(f"overlapping phase timers for {event}")

    start = cpu_ns()
    run = step.command("antt", "check", "-j", "1", table / "src", cache=cache)
    check_ns = cpu_ns() - start
    (root / "check.log").write_text(run.stdout + run.stderr)
    return dict(event=event, hits=hits, prep_cpu_ns=total, check_cpu_ns=check_ns,
                phase_cpu_ns={**{phase: times[phase] for _, _, phase in phases},
                              "other": other}, phase_calls=expected_counts)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path, help="new directory for private sources and caches")
    cli.add_argument("--event", choices=stage.EVENTS, help=argparse.SUPPRESS)
    args = cli.parse_args()
    base = args.base.resolve()
    if args.event:
        print(json.dumps(measure_event(base, args.event), sort_keys=True))
    else:
        base.mkdir()
        for event in stage.EVENTS:
            subprocess.run([sys.executable, __file__, str(base), "--event", event], check=True)
