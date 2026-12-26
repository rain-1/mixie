"""Cross-check archived measurements or compare two independently constructed builds."""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path

from crates import SOURCES
from definitions import BASE, HERE, TABLE, require
from measure import GROUPS, KERNELS, MODES, order, summary
from prepare import BIND, LINKED, objects, reviewed, signatures
from store import CLAIMS, digest, key

MODULES = {"stock": [], "take": ["Take"], "offsets": ["Offsets"], "staged": ["Offsets", "Take"]}


def load(path):
    return json.loads(path.read_text())


def comparable(root):
    manifest = load(root/"manifest.json")
    for name, info in manifest["clients"].items():
        cache = objects(root/name/"cache")
        require(key(cache) == info["objects"], f"changed cache for {name}")
        for kind in MODULES[name.split("-")[1]]:
            require(cache[f"InstrTable.Fast{kind}.oantt"] == manifest["receipts"][kind]["object"],
                    f"{kind} differs in {name}")
        del info["elaboration_ns"]
    return manifest


def check(directory, groups, receipts):
    manifest = load(directory/"manifest.json")
    require(manifest["receipts"] == receipts, "cross-client receipts differ")
    for group in groups:
        stock = manifest["clients"][f"{group}-stock"]
        for mode, kinds in MODULES.items():
            info = manifest["clients"][f"{group}-{mode}"]
            require(info["reused"] == [f"InstrTable.Fast{k}.oantt" for k in kinds] and
                    info["modules"] == stock["modules"] + len(kinds) and
                    info["statements"] == stock["statements"], "unexpected proof graph")
    report = load(directory/"summary.json")
    require(key(manifest) == report["manifest"], "timed a different graph")
    rows = []
    for kernel in KERNELS:
        for line in (directory/f"{kernel}.jsonl").read_text().splitlines():
            row = json.loads(line)
            require(row["kernel"] == kernel and row["order"] == order(row["index"]),
                    "unexpected sample order")
            for label in row["order"]:
                require(all(row[label][k] > 0 for k in ("cpu_ns", "wall_ns", "rss_kib")),
                        "invalid measurement")
            rows.append(row)
    counts = Counter((r["group"], r["kernel"], r["index"]) for r in rows)
    rounds = report["rounds"]
    expected = {(g, k, i): 1 for g in groups for k in KERNELS for i in range(rounds)}
    require(rounds >= 10 and rounds % 10 == 0 and counts == expected, "incomplete rounds")
    for mode in MODES:
        results = summary(rows, mode)
        require(results == report["results"][mode], "summary disagrees with raw times")
        cost = sum(receipts[k]["cpu_ns"] for k in MODULES[mode])
        for name, values in results.items():
            cpu = values["cpu_ns"]
            gain = cpu["paired_gain"]
            payback = ceil(cost/gain) if gain > 0 else "-"
            print(f"{mode:7} {name:15} CPU {cpu['paired_ratio']-1:+6.1%}"
                  f"  stock gap {cpu['aa_gap']:.1%}  wins {cpu['wins']:2}/{rounds}"
                  f"  module CPU payback {payback}")
    return len(rows)*5


def verify():
    dest = HERE/"results"
    receipts = load(dest/"linked/manifest.json")["receipts"]
    require(reviewed(TABLE), "changed input definitions")
    for kind, data in receipts.items():
        spec = data["identity"]
        require(data["claims"] == [f"InstrTable.Fast{kind}.{law}" for law in CLAIMS[kind]],
                "unexpected laws")
        for parent, value in spec["parents"].items():
            require(digest(TABLE/f"src/{parent}.antt") == value, "parent changed")
        for path, value in spec["env"]["generator"].items():
            require(digest(HERE/path) == value, "generator changed")
        require(digest(dest/f"Fast{kind}.antt") == data["source"], "different residual source")
    inputs = load(dest/"crates/manifest.json")["inputs"]
    require(set(inputs) == set(SOURCES), "different crate set")
    for name, path in SOURCES.items():
        require(inputs[name]["source"] == digest(BASE/path), "changed crate source")
    log = dest/"audits.txt"
    lines = log.read_text().splitlines()
    dependencies = [line for line in lines if line.startswith("-- it rests on ")]
    require(len(dependencies) == 37 and all(r.endswith("; axioms: none") for r in dependencies),
            "missing or nonempty kernel audit")
    signatures(log, ["Codec.decode-law", "Codec.encode-law", "Reader.client-law"] +
               [name for receipt in receipts.values() for name in receipt["claims"]])
    for group, names in (("table", BIND), ("theorem", BIND+LINKED),
                         ("crates", [f"RoundTrips.check-{n}" for n in SOURCES])):
        folder = "crates" if group == "crates" else "linked"
        built = load(dest/folder/"manifest.json")["clients"][f"{group}-staged"]
        require(key(signatures(log, names)) == built["statements"], "different public interface")
    count = check(dest/"linked", GROUPS, receipts) + check(dest/"crates", ("crates",), receipts)
    print(f"PASS {count} full replays accounted for")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("COLD", "WARM"))
    args = parser.parse_args()
    if args.compare:
        cold, warm = args.compare
        require(comparable(cold) == comparable(warm), "changed build or receipt")
        print("PASS identical receipts and proof objects")
    else:
        verify()
