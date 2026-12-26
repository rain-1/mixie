"""Measure stock frontend cache restoration using disposable copies."""
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time

SCALE = Path(__file__).resolve().parents[2] / "scale"
sys.path.insert(0, str(SCALE))
from workload import PROJECTS, command, cpu_ns, guard, key

TRANSITIONS = (("cold", "proof"), ("proof", "offsets"), ("offsets", "common"))
ARMS = ("objects", "full", "auxiliary", "empty")


def restore(source, cache, arm):
    cache.mkdir()
    restored = {"objects": 0, "auxiliary": 0}
    for path in sorted(source.rglob("*")):
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):
            raise ValueError(f"unexpected cache entry {path}")
        category = "objects" if path.parent == source and path.suffix == ".oantt" else "auxiliary"
        if arm in (category, "full"):
            target = cache / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            restored[category] += target.stat().st_size
    return restored


def measure(ref, root, pins, previous, event, index, arm):
    fixture = ref / f"stock-{event}" / event
    root.mkdir(parents=True)
    table = root / "table"
    clients = root / "clients"
    shutil.copytree(fixture / "table", table)
    shutil.copytree(fixture / "clients", clients)
    for config in clients.glob("*/antt-project.json"):
        data = json.loads(config.read_text())
        for name, value in data["mounts"].items():
            path = Path(value)
            if path.is_relative_to(fixture):
                data["mounts"][name] = str(root / path.relative_to(fixture))
        config.write_text(json.dumps(data))
    cache = root / "cache"
    wall, cpu = time.monotonic_ns(), cpu_ns()
    byte_counts = restore(ref / f"stock-{previous}" / "cache", cache, arm)
    restore_cpu, restore_wall = cpu_ns() - cpu, time.monotonic_ns() - wall
    checks = {}
    for name in PROJECTS:
        project = table if name == "instrtable" else clients / name
        cpu = cpu_ns()
        command("antt", "check", "-j", "1", project / "src", cache=cache)
        checks[name] = cpu_ns() - cpu
    cpu = cpu_ns()
    expected = guard.union(pins["graphs"][f"stock-{event}"]["files"])
    guard.check(cache, expected)
    print(json.dumps(dict(previous=previous, event=event, round=index, arm=arm,
                          restored_bytes=byte_counts, restore_cpu_ns=restore_cpu,
                          restore_wall_ns=restore_wall, check_cpu_ns=sum(checks.values()),
                          project_cpu_ns=checks, identity_cpu_ns=cpu_ns() - cpu,
                          objects=len(expected), object_identity=key(expected)), sort_keys=True),
          flush=True)


def run(ref, scratch):
    pins = json.loads((SCALE / "pins.json").read_text())
    if os.sched_getaffinity(0) != {3}:
        raise ValueError("use CPU 3")
    scratch.mkdir()
    os.environ["TMPDIR"] = str(scratch)
    for index in range(3):
        for offset in range(3):
            previous, event = TRANSITIONS[(index + offset) % 3]
            for arm in ARMS[index:] + ARMS[:index]:
                root = scratch / f"{index}-{event}-{arm}"
                measure(ref, root, pins, previous, event, index, arm)
                shutil.rmtree(root)


if __name__ == "__main__":
    run(*(Path(path).resolve() for path in sys.argv[1:]))
