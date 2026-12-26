"""Measure probe subprocesses and the effect of returning prerequisite objects."""
import argparse
import json
from pathlib import Path
import shutil
import sys

MODULAR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(MODULAR / "scale"))
import stage

step = stage.step
import offsets
import parser_batch


def inventory(cache):
    return {p.name: step.store.digest(p) for p in cache.glob("*.oantt")}


def profile(base, event, prior_cache, reuse):
    base.mkdir()
    cache = base / "cache"
    if prior_cache:
        if not prior_cache.is_dir():
            raise ValueError(f"missing prior cache: {prior_cache}")
        step.seed(prior_cache, cache)
    sources = base / "sources"
    env = step.environment()
    if event != "cold":
        previous = stage.EVENTS[stage.EVENTS.index(event) - 1]
        previous_table = step.prepare_table(base / "previous", previous)
        for kind, key in step.identities(previous_table, env).items():
            data = (step.DERIVE / f"results/Fast{kind}.antt").read_bytes()
            step.artifacts.publish(sources, key, step.PINNED[kind]["source"], data)

    initial = inventory(cache)
    commands, returned = [], {}
    cpu = step.store.cpu_ns
    original_seed = step.seed

    def seed(source, target):
        if target == cache:
            before = inventory(cache)
            if reuse:
                original_seed(source, cache)
            added = inventory(cache).keys() - before.keys()
            returned[source.parent.name] = sorted(added)
        else:
            original_seed(source, target)

    def wrap(kind, original):
        def command(*args, **kwargs):
            start = cpu()
            result = original(*args, **kwargs)
            commands.append(dict(kind=kind, operation=args[1],
                                 query=args[3] if args[1] == "nf" else None,
                                 cpu_ns=cpu() - start))
            return result
        return command

    step.seed = seed
    parser_batch.command = wrap("Take", step.command)
    offsets.command = wrap("Offsets", step.command)
    start = cpu()
    try:
        table, hits = stage.prepare(base, cache, sources, event, True, environment=env)
    finally:
        step.seed = original_seed
        parser_batch.command = offsets.command = step.command
    prep = cpu() - start
    before = inventory(cache)
    start = cpu()
    check = step.command("antt", "check", "-j", "1", table / "src", cache=cache)
    check_ns = cpu() - start
    (base / "check.log").write_text(check.stdout + check.stderr)
    after = inventory(cache)
    return dict(event=event, reuse=reuse, hits=sorted(hits), commands=commands,
                initial_objects=len(initial), returned=returned, prep_cpu_ns=prep,
                check_cpu_ns=check_ns, unchanged_after_check=sorted(
                    name for name in set(before) & set(after) if before[name] == after[name]),
                rebuilt_or_added=sorted(name for name, digest in after.items()
                                        if before.get(name) != digest))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("prior_data", type=Path)
    args = cli.parse_args()
    args.work.mkdir()
    for event, previous in [("cold", None), ("offsets", "proof"), ("common", "offsets")]:
        prior = args.prior_data / previous / "cache" if previous else None
        for reuse in [True, False]:
            data = profile(args.work / f"{event}-{reuse}", event, prior, reuse)
            if data["hits"] != (["Take"] if event == "offsets" else []):
                raise ValueError(f"unexpected generated-source hits: {data['hits']}")
            print(json.dumps(data, sort_keys=True))
