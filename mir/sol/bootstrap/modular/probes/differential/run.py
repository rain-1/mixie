"""Compare direct generation with fresh AnTT normalizer probes."""
import argparse
import hashlib
import json
from pathlib import Path
import sys


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(bootstrap, work):
    sys.path.insert(0, str(bootstrap / "modular"))
    from step import edit_source, prepare_table, require
    from parser_batch import generate as take
    from offsets import generate as offsets

    work.mkdir(parents=True)
    cases = {
        "cold": ("cold", (2, 4, 8, 16)),
        "proof": ("proof", (8,)),
        "offsets": ("offsets", (8,)),
        "common": ("common", (8,)),
        "changed": ("common", (3, 8, 15)),
    }
    for case, (event, widths) in cases.items():
        root = work / case
        root.mkdir()
        table = prepare_table(root, event)
        if case == "changed":
            edit_source(table / "src/Bytes.antt", "take n (p + 1) xs", "take n (p + 2) xs")
            edit_source(table / "src/Checksum.antt", "take-front 8 (drop-front (8 * i) xs)",
                        "take-front 2 (drop-front (10 * i) xs)")
        inputs = {path.stem: digest(path.read_bytes())
                  for path in sorted((table / "src").glob("*.antt"))}
        for name, generator, args in [
            *(("Take", take, (width,)) for width in widths),
            ("Offsets", offsets, ()),
        ]:
            label = name + ("-" + str(args[0]) if args else "")
            absent = root / (label + "-direct")
            direct = generator(absent, table, *args, direct=True).encode()
            stock = generator(root / (label + "-probe"), table, *args).encode()
            require(not absent.exists(), f"{case} {label}: direct path created probe")
            require(direct == stock, f"{case} {label}: sources differ")
            if case == "changed":
                marker = b"p + 2 + 2" if name == "Take" else b"b30 + 256 * (b31 + 0)"
                require(marker in direct, f"{case} {label}: changed reduction was not emitted")
            print(json.dumps(dict(case=case, target=label, inputs={
                key: inputs[key] for key in ("Accounting", "Bytes", "Checksum")
            }, direct=digest(direct), probe=digest(stock), size=len(stock)), sort_keys=True))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bootstrap", type=Path)
    cli.add_argument("work", type=Path)
    args = cli.parse_args()
    run(args.bootstrap.resolve(), args.work.resolve())
