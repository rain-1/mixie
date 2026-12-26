"""Probe invalidation and corruptions without writing to the published specialization."""
import argparse
import json
from pathlib import Path
import shutil

import codec
from clients import linked
from definitions import HERE, TABLE, command, project, require
from prepare import PINS, reviewed
from store import audit, fingerprint, identity, install, prepare, verify


def refused(label, action):
    try:
        action()
    except ValueError as err:
        print("PASS", label, err, flush=True)
        return
    raise AssertionError(f"accepted {label}")


def test(work, temp, store):
    manifest = json.loads((work / "manifest.json").read_text())
    env = fingerprint()
    spec = manifest["receipts"]["Take"]["identity"]
    width = spec["width"]
    entry, data = prepare(store, "Take", width, env)
    require(manifest["receipts"]["Take"] == data, "expected the original cached module")
    offsets, lanes = prepare(store, "Offsets", 32, env)
    require(manifest["receipts"]["Offsets"] == lanes, "offsets were rebuilt")
    temp.mkdir(parents=True)
    test = temp / "third-client"
    project(test, "Reader", work/"table-staged")
    shutil.copyfile(HERE/"Controls.antt", test/"src/Lib.antt")
    entries = [(entry, spec), (offsets, lanes["identity"])]
    codec.check(temp/"codec", work/"table-staged", entries, env)
    install(entries, test, env)
    stamps = {p: p.stat().st_mtime_ns for p in (test/"cache").glob("*.oantt")}
    command("antt", "check", test/"src", cache=test/"cache")
    require(len(stamps) == 2 and all(p.stat().st_mtime_ns == t for p, t in stamps.items()),
            "recompiled for an additional client")
    names = ("client-law", "empty", "two-blocks", "rest", "short", "bad-region", "short-region",
             "exact-region", "large-cursor", "no-blocks", "partial-block", "one-block",
             "plus-one", "next-block")
    audit(test/"cache", ["Reader."+name for name in names], test/"audit.log")
    print("PASS client law and thirteen boundary claims in both kernels", flush=True)

    stale = temp/"stale"
    project(stale, "InstrTable")
    for name in PINS:
        shutil.copyfile(TABLE/f"src/{name}.antt", stale/f"src/{name}.antt")
    require(reviewed(stale), "changed input before mutation")
    dep = stale/"src/Bytes.antt"
    original = (TABLE/"src/Bytes.antt").read_text()
    dep.write_text(original.replace("pos = p; rest = xs", "pos = 0; rest = xs"))
    require(dep.read_text() != original and not reviewed(stale), "changed parent accepted")
    refused("changed parent", lambda: verify(entry, identity("Take", width, env, stale)))
    refused("changed stride", lambda: verify(entry, identity("Take", width+1, env)))
    refused("changed extensions", lambda: verify(entry, {**spec, "env": {**env, "native":[]}}))
    copy = temp / entry.name
    shutil.copytree(entry, copy)
    obj = copy/"cache/InstrTable.FastTake.oantt"
    obj.write_bytes(obj.read_bytes()[:-1])
    refused("truncated object", lambda: verify(copy, spec))
    src = copy/"src/FastTake.antt"
    src.write_text(src.read_text().replace("batch n (p + 1", "batch n (p + 0", 1))
    refused("changed source", lambda: verify(copy, spec))
    dep.write_text(original)
    parent = stale/"src/Checksum.antt"
    parent.write_text(parent.read_text() + "\n-- changed offset dependency\n")
    refused("changed offset parent", lambda: verify(offsets, identity("Offsets", 32, env, stale)))
    verify(entry, identity("Take", width, env, stale))
    print("PASS independent parser remains usable", flush=True)
    shutil.copyfile(src, stale/"src/FastTake.antt")
    (stale/"src/Lib.antt").write_text("pub mod Bytes\npub mod FastTake\n")
    bad = command("antt", "check", "--no-cache", stale/"src/FastTake.antt", status=1)
    require("batch-law" in bad.stderr+bad.stdout, "cursor mutation missed the proof")
    print("PASS a wrong cursor fails the universal law", flush=True)
    wrong = temp/"wrong-lane"
    project(wrong, "InstrTable")
    for parent in ("Bytes", "Checksum"):
        shutil.copyfile(TABLE/f"src/{parent}.antt", wrong/f"src/{parent}.antt")
    (wrong/"src/Lib.antt").write_text("pub mod Bytes\npub mod Checksum\npub mod FastOffsets\n")
    text = (offsets/"src/FastOffsets.antt").read_text()
    (wrong/"src/FastOffsets.antt").write_text(text.replace("mix l.a ", "mix l.b ", 1))
    bad = command("antt", "check", "--no-cache", wrong/"src", status=1)
    require("walk-law" in bad.stderr+bad.stdout, "lane mutation missed the proof")
    print("PASS a wrong lane fails the universal law", flush=True)
    proof = linked(temp/"changed-image", work/"table-staged", changed=True)
    bad = command("antt", "check", "-j", "1", proof/"src", cache=proof/"cache", status=1)
    require("in `linked-image`" in bad.stdout+bad.stderr and "TypeMismatch" in bad.stdout+bad.stderr,
            "changed bytes missed linked-image")
    print("PASS changed producer image fails at linked-image", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("temp", type=Path)
    parser.add_argument("--store", type=Path)
    args = parser.parse_args()
    test(args.work.resolve(), args.temp.resolve(), (args.store or args.work/"store").resolve())
