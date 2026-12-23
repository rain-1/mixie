"""Replay a generated edit plan against the typed and lockstep proof inputs."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bridge"))
from control import ALLOCATIONS, WORK, audit_sites, predict, read_graph, reconstruct, require, version
from direct.build import ANTT
from direct.graph import table
from direct.pack import pack
from direct.validate import FUNCTION

MIR = HERE.parents[2]


def generated_listing(records, before, policy, source):
    sites = [(site, mode) for site in audit_sites(source["input"])
             for mode in ((None, 0, 1) if site.owner in policy else (None,))]
    require(isinstance(records, list) and len(records) == len(sites),
            "missing or extra generated projections")
    edits = {}
    seen = set()
    for record, (site, mode) in zip(records, sites):
        caller = version(site.owner, mode)
        key = (caller, site.block)
        require(key not in seen, f"duplicate projection {key}")
        seen.add(key)
        require(isinstance(record, dict) and set(record) == {
            "caller", "block", "source_edges", "edit", "words"
        }, f"{key}: invalid record fields")
        require(record["caller"] == caller and type(record["block"]) is int
                and record["block"] == site.block
                and json.dumps(record["source_edges"]) == json.dumps(site.edges),
                f"{key}: changed source site or edges")
        change, _ = predict(site, mode, lambda request: (0, record["words"]))
        require(json.dumps(record["edit"]) == json.dumps(change),
                f"{key}: edit differs from emitted words")
        if change is not None:
            edits[key] = change
    return reconstruct(before, policy, edits)


def exact_listing(generated, audited):
    require(ALLOCATIONS.sub("", generated) == ALLOCATIONS.sub("", audited),
            "generated listing differs from audited output")


def reject(action, expected):
    try:
        action()
    except ValueError as error:
        require(expected in str(error), f"unexpected rejection: {error}")
        return
    raise ValueError(f"mutation passed admission: expected {expected}")


def mutations(records, before, policy, source, generated, audited):
    call = deepcopy(records)
    edge = next(row for row in call if row["caller"] == "eval::mixie1_force"
                and row["block"] == 1)
    require(edge["edit"] == ["call", "eval::mixie1_chase"], "missing recursive call")
    edge["edit"][1] = "eval::mixie0_chase"
    reject(lambda: generated_listing(call, before, policy, source), "edit differs")

    # Mutate the reconstructed listing, where operands and opaque effects live.
    for name, old, new in (
        ("eval::mixie1_force", "eval::mixie1_chase(copy _1,", "eval::mixie1_chase(move _1,"),
        ("eval::mixie1_force", "return: bb2, unwind: bb11", "return: bb2, unwind: bb9"),
        ("advice::tick", "advice::Stop::Limit(2_u8)", "advice::Stop::Limit(1_u8)"),
        ("knot::eval_force", "advice::stack", "advice::cut"),
    ):
        body = next(match for match in FUNCTION.finditer(generated) if match[1] == name)
        require(body[0].count(old) == 1, f"ambiguous mutation in {name}: {old}")
        bad = generated[:body.start()] + body[0].replace(old, new) + generated[body.end():]
        reject(lambda: exact_listing(bad, audited), "listing differs")


def replay(stock, frontend):
    with tempfile.TemporaryDirectory() as cache:
        subprocess.run([frontend, "check", "src"], cwd=MIR,
                       env=dict(os.environ, ANTT_CACHE_DIR=cache), check=True)
        result = subprocess.run(
            [stock, "--kernel", "both", "--allow-native-ext", "nat,char,string",
             "-j", "3", cache], cwd=MIR, check=True, text=True, capture_output=True)
        log = result.stdout + result.stderr
        checked = re.search(r"^checked: ([1-9]\d*) items", log, re.M)
        require(checked and "kernel: new" in log and "kernel: proved" in log
                and "passed" in log, log)
        print(f"Both stock kernels replayed {checked[1]} checked items.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--frontend", type=Path, default=ANTT / "target/release/antt")
    args = parser.parse_args()
    directory = WORK
    before = (directory / "before.mir").read_text()
    audited = (directory / "kernel.mir").read_text()
    policy = {name: int(slot) for name, slot in
              (line.split() for line in (directory / "policy").read_text().splitlines())}
    source = read_graph(directory)
    records = json.loads(args.plan.read_text())
    generated = generated_listing(records, before, policy, source)
    exact_listing(generated, audited)
    graph, counts = table(before, generated, policy, directory / "typed")
    typed, typed_counts = pack(directory / "raw")
    require(graph == (MIR / "src/KernelGraph.antt").read_text(), "lockstep proof input differs")
    require(typed == (MIR / "src/KernelTyped.antt").read_text(), "typed proof input differs")
    mutations(records, before, policy, source, generated, audited)
    print(f"Matched {len(records)} projections, {counts['blocks']} source blocks and "
          f"{typed_counts['blocks']} typed blocks. Rejected five mutations.", flush=True)
    replay(directory / "stock", args.frontend.resolve())


if __name__ == "__main__":
    main()
