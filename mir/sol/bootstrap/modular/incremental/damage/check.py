"""Check incremental stock-cold recovery using two damaged object blobs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify(verifier, work, state):
    result = subprocess.run(
        [sys.executable, "-B", str(verifier), str(work), str(state), "inc", "cold"],
        check=True, stdout=subprocess.PIPE, text=True,
    )
    row = json.loads(result.stdout)
    lines = (work / "joint-audit.log").read_text().splitlines()
    reports = [(line, lines[i + 1].split('": ', 1)[1]) for i, line in enumerate(lines)
               if line.startswith("kernel: ")]
    require([name for name, _ in reports] == ["kernel: new", "kernel: proved"],
            "missing kernel reports")
    require(all(report.startswith("177 modules checked;") for _, report in reports)
            and lines[-1] == "passed", "incomplete kernel audit")
    return dict(row, reports=dict(reports))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verifier", type=Path)
    parser.add_argument("run", type=Path, help="new directory for all work and state")
    parser.add_argument("--seed", type=Path, help="optional stock-cold state to copy")
    args = parser.parse_args()
    args.run.mkdir()
    state = args.run / "state"
    if args.seed is None:
        identity = verify(args.verifier, args.run / "seed", state)["identity"]
    else:
        shutil.copytree(args.seed, state)
        identities = [path.name for path in state.iterdir() if (path / "objects").is_dir()]
        require(len(identities) == 1, "expected one object namespace in the seed")
        identity = identities[0]

    pins = args.verifier.parent.parent / "scale" / "pins.json"
    files = json.loads(pins.read_text())["graphs"]["stock-cold"]["files"]["joint"]
    store = state / identity / "objects"
    removed = "SolBootstrapABI.oantt"
    corrupted = "SegCert.oantt"
    require(all(digest(store / sha) == sha for sha in files.values()), "invalid seed")
    require(len(set(files.values())) == len(files) == 177, "unexpected stock graph")
    (store / files[removed]).unlink()
    (store / files[corrupted]).write_bytes(b"damaged object\n")

    repaired = verify(args.verifier, args.run / "repair", state)
    require(repaired["identity"] == identity and repaired["restored"] == 175
            and repaired["roots"] == ["abi", "segcert"], "unexpected repair schedule")
    published = {name: digest(store / files[name]) for name in (removed, corrupted)}
    require(published == {name: files[name] for name in published}, "incorrect published bytes")

    warm = verify(args.verifier, args.run / "warm", state)
    require(warm["identity"] == identity and warm["restored"] == 177
            and warm["roots"] == [], "expected full restoration")
    print(json.dumps(dict(deleted=removed, corrupted=corrupted, published=published,
                          repaired=repaired, warm=warm), indent=2))


if __name__ == "__main__":
    main()
