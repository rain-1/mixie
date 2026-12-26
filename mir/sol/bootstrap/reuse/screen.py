"""Optional tuning cases on the real decoder. Keep timing separate from primary trials."""
import argparse
import json
from pathlib import Path

from clients import library
from definitions import TABLE, require
from measure import sample
from prepare import BIND, build, objects, reviewed
from store import export, fingerprint, key, prepare

CASES = {
    "four": [("Take", 4)],
    "sixteen": [("Take", 16)],
    "append": [("Join", 8)],
    "length": [("Size", 8)],
    "front": [("Front", 8)],
    "fixed": [("One", 1), ("Four", 4), ("Eight", 8)],
}


def screen(root, output):
    require(reviewed(TABLE), "changed input")
    env = fingerprint()
    manifest = json.loads((root/"manifest.json").read_text())
    stock = root/"table-stock/cache"
    require(key(objects(stock)) == manifest["clients"]["table-stock"]["objects"], "stale baseline")
    output.mkdir(parents=True)
    records = {}
    for case, variants in CASES.items():
        dest = output/case
        dest.mkdir()
        entries = []
        for kind, width in variants:
            path, data = prepare(output/"store", kind, width, env)
            entries.append((path, data["identity"]))
        export(entries, dest/"export", env)
        table = library(dest/"table", dest/"export", fixed=case == "fixed")
        result = build(table, BIND, entries, env)
        require(result["statements"] == manifest["clients"]["table-stock"]["statements"],
                "changed binding statements")
        staged = table/"cache"
        records[case] = dict(variants=variants, info=result)
        for kernel in ("new", "proved"):
            pairs = []
            for pair in ((stock, staged), (staged, stock)):
                calls = [sample(c, kernel) for c in pair]
                pairs.append(calls if pair[0] == stock else calls[::-1])
            records[case][kernel] = pairs
            print(case, kernel, [[r["cpu_ns"]//1_000_000 for r in p] for p in pairs], flush=True)
        (output/"screen.json").write_text(json.dumps(records, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    screen(args.work.resolve(), args.output.resolve())
