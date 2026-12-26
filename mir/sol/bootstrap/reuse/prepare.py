"""Build the two real clients against stock and independently checked modules."""
import argparse
import json
from pathlib import Path
import time

from clients import library, linked
from definitions import TABLE, command, require
from store import CLAIMS, audit, digest, export, fingerprint, install, key, prepare

BIND = ["InstrTable.Bind." + n for n in ("decode-pinned", "decode-canonical", "encode-pinned",
                                         "bind-sound", "bind-pinned")]
LINKED = ["SolBootstrapLawFive." + n for n in ("theorem-eight", "linked-image", "linked-table")]
PINS = {
    "Checksum": "50665e21f43d2224bd58adf242753fed6bbfb5fc16e5fe9ea9bd7ade282f6c13",
    "Image": "235d56bcad0ec5008c4488daebc55654dd58091f44637d271c9f023aca7c76b3",
    "Bytes": "6ed9f4033d6beb6f44d636e6d275af333780b43a5f38acc7348e368b61ed6047",
    "Unit": "e15157578a05382824a7a2613cdd6da79ba449d7ed965b111677e0a4f4875e5e",
    "Wire": "fac63820895156693c5504a9ea05b13b7354f5193e498aea46c7c8d4e0ac729b",
}


def reviewed(table):
    return all(digest(table / f"src/{name}.antt") == pin for name, pin in PINS.items())


def objects(cache):
    return {p.name: digest(p) for p in sorted(cache.glob("*.oantt"))}


def signatures(log, names):
    text = log.read_text().splitlines()
    out = {}
    for name in names:
        rows = {line for line in text if line.startswith(f'"{name}" : ')}
        require(len(rows) == 1, f"missing or ambiguous statement {name}")
        out[name] = rows.pop()
    return out


def build(root, names, entries, env):
    cache = root/"cache"
    install(entries, root, env)
    stamps = {p: p.stat().st_mtime_ns for p in cache.glob("*.oantt")}
    started = time.monotonic_ns()
    run = command("antt", "check", "-j", "1", root/"src", cache=cache)
    elapsed = time.monotonic_ns() - started
    (root/"check.log").write_text(run.stdout + run.stderr)
    for path, stamp in stamps.items():
        require(path.stat().st_mtime_ns == stamp, "specialization was rebuilt")
        artifacts = [entry/"cache"/path.name for entry, _ in entries]
        require(any(f.is_file() and path.read_bytes() == f.read_bytes() for f in artifacts),
                "specialization was changed")
    log = root/"audit.log"
    laws = [f"InstrTable.Fast{spec['kind']}.{law}" for _, spec in entries
            for law in CLAIMS[spec["kind"]]]
    audit(cache, names + laws, log)
    all_files = objects(cache)
    result = dict(objects=key(all_files), modules=len(all_files), elaboration_ns=elapsed,
                  reused=sorted(p.name for p in stamps), statements=key(signatures(log, names)))
    print(root.name, result, flush=True)
    return result


def setup(work, store, width):
    require(reviewed(TABLE), "unreviewed sites, keep the original clients")
    work.mkdir(parents=True)
    env = fingerprint()
    entries = {}
    manifest = dict(receipts={}, clients={})
    for kind, size in (("Take", width), ("Offsets", 32)):
        entry, data = prepare(store, kind, size, env)
        entries[kind] = (entry, data["identity"])
        manifest["receipts"][kind] = data
    for mode, kinds in (("stock", []), ("staged", ["Take", "Offsets"]),
                        ("take", ["Take"]), ("offsets", ["Offsets"])):
        active = [entries[k] for k in kinds]
        folder = work/f"export-{mode}"
        export(active, folder, env)
        table = library(work/f"table-{mode}", folder if active else None)
        proof = linked(work/f"theorem-{mode}", table)
        for group, root, claims in (("table", table, BIND), ("theorem", proof, BIND+LINKED)):
            result = build(root, claims, active, env)
            manifest["clients"][root.name] = result
            stock = manifest["clients"][f"{group}-stock"]
            require(stock["statements"] == result["statements"], "public statements changed")
            require(result["modules"] == stock["modules"] + len(kinds), "unexpected module graph")
    (work/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--store", type=Path, help="private specialization cache")
    parser.add_argument("--width", type=int, default=8)
    args = parser.parse_args()
    base = args.work.resolve()
    setup(base, args.store.resolve() if args.store else base/"store", args.width)
