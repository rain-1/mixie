"""Re-establish live generator receipts without modifying the historical archive."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0, str(BASE / "derive"))
from prepare_clients import TABLE, derive, environment, offsets, parser, require


def review(root):
    root.mkdir(parents=True)
    old = json.loads((BASE / "derive/results/manifest.json").read_text())["receipts"]["generated"]
    env = environment()
    receipts = {}
    for kind, width in (("Take", 8), ("Offsets", 32)):
        entry, record = derive(root, kind, width, env)
        for field in ("object", "source", "claims"):
            require(record[field] == old[kind][field], f"{kind} changed {field}")
        prior = old[kind]["identity"]
        require(record["identity"] == dict(prior, env=env), f"{kind} input changed")
        require(env == dict(prior["env"], derive=env["derive"]), "checker or library drift")
        unused = root / "unused"
        direct = (parser(unused, TABLE, width, direct=True) if kind == "Take"
                  else offsets(unused, TABLE, direct=True))
        require(not unused.exists(), "direct reduction touched probe directory")
        require(direct.encode() == (entry / f"src/Fast{kind}.antt").read_bytes(),
                f"{kind} reduction diverged")
        receipts[kind] = {key: record[key] for key in ("identity", "object", "source", "claims")}
    return receipts


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    print(json.dumps(review(cli.parse_args().work.resolve()), indent=2, sort_keys=True))
