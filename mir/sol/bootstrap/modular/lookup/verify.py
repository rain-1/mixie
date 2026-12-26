"""Recompute the original workload identity and read ranking without a diagnostic binary."""
import json
from pathlib import Path
from count import BASE, HERE, CLAIMS, PROJECT, CONTROL, IMPORTS, definitions, sha, require

data = json.loads((HERE / "reads.json").read_text())
for name in ("left", "right"):
    row = data["controls"][name]
    require(row["source"] == sha(CONTROL.replace("CHOICE", name).encode()), "changed control")
    require({k: n for k, n in row["reads"].items() if k.startswith("Lookup.")} ==
            {"Lookup." + name: 1}, "failed name control")
profile = data["producer"]
source = IMPORTS + (BASE / "law5/Semantics.antt").read_text() + "\n" + "\n\n".join(
    definitions() + [(BASE / "producer7/Simulation.antt").read_text()]) + "\n"
require(profile["source"] == sha(source.encode()), "changed producer proof")
require(profile["claims"] == [PROJECT + "." + claim for claim in CLAIMS], "changed claims")
counts = profile["reads"]
require(all(type(v) is int and v > 0 for v in counts.values()), "invalid count")
target = counts[PROJECT + ".successors"]
local = {n: v for n, v in counts.items() if n.startswith(PROJECT + ".")}
for scope, table in (("all", counts), ("project", local)):
    rank = 1 + sum(n > target for n in table.values())
    print(scope, "definitions", len(table), "reads", sum(table.values()), "successors", target,
          "rank", rank, "ties including target", sum(n == target for n in table.values()))
