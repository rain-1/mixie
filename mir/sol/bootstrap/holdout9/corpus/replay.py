"""Seal independent stock judgments and verify a reserved evaluation round."""

import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile

from generate import SPLITS, VERSIONS, digest, generate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
STOCK = {
    "antt": "be9ada23bb0a9af483c06be207f536ea835bbaa9b09f9311433f66bed7923874",
    "antt-core": "e1fddd9ab23163e8a35fa482f68299d50a880d64c9c90d61f548045730f10f31",
}
DEVELOPMENT_SEED = "development-v1"
SCHEMA = 1
LOW_FUEL = "1"


def canonical(data):
    return (json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def write_new(path, data):
    with path.open("xb") as destination:
        destination.write(canonical(data))


def toolchain(require_stock):
    tools = {}
    for name, stock_hash in STOCK.items():
        executable = shutil.which(name)
        check(executable, f"Missing {name} on PATH")
        path = Path(executable).resolve()
        sha = digest(path.read_bytes())
        check(not require_stock or sha == stock_hash, f"Unexpected stock build for {name}: {sha}")
        tools[name] = {"path": str(path), "sha256": sha}
    return tools


def fingerprints(cases):
    # Project identity includes every file together. Individual support files are
    # intentionally reused. Core siblings and the lowered-budget replay are one unit.
    seen = set()
    for name, files in cases.items():
        if "good.core.antt" in files:
            payload = files["good.core.antt"].split()
        else:
            payload = {path: text.split() for path, text in files.items()}
        fingerprint = digest(canonical(payload))
        check(fingerprint not in seen, f"Duplicate proof unit: {name}")
        seen.add(fingerprint)
    return seen


def check_splits(splits):
    seen = set()
    for split, cases in splits.items():
        current = fingerprints(cases)
        check(not (seen & current), f"Proof units cross into {split}")
        seen.update(current)


def run(tool, options, case, env, status, markers, absent=()):
    command = [tool["path"], *options]
    proc = subprocess.run(command, cwd=case, env=env, capture_output=True, text=True, timeout=60)
    received = proc.stdout + proc.stderr
    # With a private split report only the expected scenario on mismatch.
    check(proc.returncode == status and all(marker in received for marker in markers)
          and all(marker not in received for marker in absent),
          f"{case.name}/{options}: expected {status} {markers}, got status {proc.returncode}")
    return {"status": status, "markers": markers, "absent": list(absent)}


def core_judgments(stock, case, env):
    judgments = {}
    count = (case / "good.core.antt").read_text().count(" = ")
    for kernel in ("new", "proved"):
        base = ["--kernel", kernel, "-j", "1"]
        scenarios = {
            "valid": (["--show", "probe", "good.core.antt"], 0,
                      ["\npassed\n", f"checked: {count} item", "axioms: none"]),
            "corrupted": (["bad.core.antt"], 1, ["TypeMismatch:"]),
            "malformed": (["malformed.core.antt"], 1, ["Parse:"]),
            "resource": (["--step-limit", LOW_FUEL, "good.core.antt"], 3, ["ResourceLimit:"]),
        }
        for scenario, (flags, status, markers) in scenarios.items():
            judgments[f"{kernel}/{scenario}"] = run(stock, base + flags, case, env, status, markers)
    return judgments


def cache_judgments(stock, case, env):
    base = ["check", "-j", "1", "Use.antt"]
    dep = case / "Base.antt"
    original = dep.read_bytes()
    good = "1 declaration(s) admitted, 0 rejected, 0 with holes"
    judgments = {
        "cold": run(stock, base, case, env, 0, [good, "nothing from the cache"]),
        "warm": run(stock, base, case, env, 0, [good, "from the cache ON TRUST", "1 of 1 imported module(s) whole"]),
        "disabled": run(stock, base + ["--no-cache"], case, env, 0, [good],
                        absent=["from the cache ON TRUST"]),
    }
    dep.write_bytes((case / "Base.invalid").read_bytes())
    judgments["edit"] = run(stock, base, case, env, 1, ["DependsOnUnadmitted:", "TypeMismatch:"])
    dep.write_bytes(original)
    judgments["restored"] = run(stock, base, case, env, 0, [good])
    return judgments


def replay(cases, tools, private_root=None):
    judgments = {}
    with tempfile.TemporaryDirectory(prefix="holdout9-", dir=private_root) as directory:
        for name, files in cases.items():
            case = Path(directory) / name
            case.mkdir()
            for filename, text in files.items():
                (case / filename).write_text(text, encoding="utf-8")
            env = dict(os.environ, ANTT_CACHE_DIR=str(case / "cache"), TERM="dumb", LC_ALL="C.UTF-8")
            if "good.core.antt" in files:
                results = core_judgments(tools["antt-core"], case, env)
            else:
                results = cache_judgments(tools["antt"], case, env)
            judgments[name] = results
    return judgments


def policy_hashes():
    return {path.name: digest(path.read_bytes()) for path in
            (HERE / "generate.py", HERE / "replay.py", HERE / "protocol.json")}


def receipt(split, cases, judgments):
    return {"split": split, "inputs": digest(canonical(cases)),
            "judgments": digest(canonical(judgments)), "units": len(cases),
            "checks": sum(map(len, judgments.values()))}


def custody_location(directory):
    path = directory.resolve()
    check(not path.is_relative_to(ROOT) or path == ROOT / "out" / "holdout9-private",
          "Use external custody or the ignored out/holdout9-private directory")


def seal(directory, output):
    custody_location(directory)
    directory.mkdir(mode=0o700, parents=False)
    tools = toolchain(require_stock=True)
    seeds = {split: secrets.token_hex(32) for split in SPLITS[1:]}
    all_seeds = dict(seeds, development=DEVELOPMENT_SEED)
    splits = {split: generate(split, all_seeds[split]) for split in SPLITS}
    check_splits(splits)
    receipts = []
    development = None
    for split, cases in splits.items():
        judgments = replay(cases, tools, private_root=directory)
        receipts.append(receipt(split, cases, judgments))
        if split == "development":
            development = judgments
        else:
            write_new(directory / f"{split}.json",
                      {"seed": seeds[split], "judgments": judgments})
    write_new(output, {"schema": SCHEMA, "versions": VERSIONS, "policy": policy_hashes(),
                       "stock": STOCK, "splits": receipts, "development": development})


def read(path):
    return json.loads(path.read_bytes())


def verify_commitment(path):
    commitment = read(path)
    check(commitment["schema"] == SCHEMA and commitment["versions"] == VERSIONS
          and commitment["policy"] == policy_hashes() and commitment["stock"] == STOCK
          and [row["split"] for row in commitment["splits"]] == list(SPLITS),
          "Version, policy, stock binary or split commitment changed")
    return commitment


def open_round(commitment_path, commitment, split, private, freeze):
    custody_location(private.resolve().parent)
    check(private.name == f"{split}.json", "Expected the original round file in custody")
    frozen = read(freeze)
    check(frozen["split"] == split and frozen["commitment"] == digest(commitment_path.read_bytes()),
          "Freeze receipt does not name this committed round")
    tools = toolchain(require_stock=False)
    check(frozen["tools"] == tools, "Frozen executables changed")
    # Claim the round before disclosing inputs. Failed attempts also consume it.
    write_new(private.with_name(f"{split}.opened.json"), {"freeze": digest(freeze.read_bytes())})
    private_data = read(private)
    cases = generate(split, private_data["seed"])
    check_splits({"development": generate("development", DEVELOPMENT_SEED), split: cases})
    judgments = private_data["judgments"]
    expected = next(row for row in commitment["splits"] if row["split"] == split)
    check(receipt(split, cases, judgments) == expected, "Reserved input or stock judgment changed")
    check(replay(cases, tools, private_root=private.parent) == judgments, "Candidate judgment differs from stock")
    return expected["checks"]


def negative_controls():
    try:
        cases = generate("development", DEVELOPMENT_SEED)
        check_splits({"development": cases, "pretend-holdout": cases})
    except ValueError as error:
        check(str(error) == "Proof units cross into pretend-holdout", "Unexpected duplicate failure")
    else:
        raise ValueError("Leaked inputs accepted")
    with tempfile.TemporaryDirectory(prefix="holdout9-control-") as directory:
        path = Path(directory) / "once.json"
        write_new(path, {"consumed": True})
        try:
            write_new(path, {"consumed": False})
        except FileExistsError:
            pass
        else:
            raise ValueError("Round reuse accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commitment", type=Path, default=HERE / "commitment.json")
    commands = parser.add_subparsers(dest="command", required=True)
    seal_parser = commands.add_parser("seal")
    seal_parser.add_argument("custody", type=Path)
    commands.add_parser("development")
    commands.add_parser("negative-controls")
    for action in ("freeze", "evaluate"):
        sub = commands.add_parser(action)
        sub.add_argument("split", choices=SPLITS[1:])
        sub.add_argument("freeze", type=Path)
        if action == "evaluate":
            sub.add_argument("private", type=Path)
    args = parser.parse_args()
    if args.command == "seal":
        seal(args.custody, args.commitment)
        print(f"Sealed {len(SPLITS)} stock-checked splits")
        return
    if args.command == "negative-controls":
        negative_controls()
        print("Rejected duplicate inputs and a second disclosure")
        return
    commitment = verify_commitment(args.commitment)
    if args.command == "development":
        cases = generate("development", DEVELOPMENT_SEED)
        results = replay(cases, toolchain(require_stock=True))
        check(results == commitment["development"]
              and receipt("development", cases, results) == commitment["splits"][0],
              "Development inputs or stock judgments differ")
        print(f"Matched {commitment['splits'][0]['checks']} stock judgments")
    elif args.command == "freeze":
        write_new(args.freeze, {"split": args.split, "commitment": digest(args.commitment.read_bytes()),
                                "tools": toolchain(require_stock=False)})
        print("Recorded binary and round commitment")
    else:
        count = open_round(args.commitment, commitment, args.split, args.private, args.freeze)
        print(f"Matched {count} precommitted stock judgments")


if __name__ == "__main__":
    main()
