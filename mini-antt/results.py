"""Audit recorded answer sets, then summarize per-call costs from raw samples."""
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from cross import HERE, digest, proof, require

NAMES = ("triangle", "walk", "indexed", "higher", "poly", "shadow")
SIZES = (64, 1024, 4096)
MODES = ("interp", "mix", "lowered")


def rows(path):
    with path.open() as f:
        yield from csv.DictReader(f, delimiter="\t")


def review(root):
    terms = (root/"terms.antt").read_text()
    program = (HERE/"Prelude.antt").read_text() + terms
    answers = [line.split() for line in (root/"answers.tsv").read_text().splitlines()]
    values = {f"{name}-{n}": int(value) for name, n, value in answers}
    require(len(values) == len(answers) == 68, "wrong case set")
    expected = program + "".join(proof(*item) for item in answers)
    require(expected == (root/"checked.antt").read_text(), "different checked source")
    verdict = json.loads((root/"verdict.json").read_text())
    for file in ("terms.antt", "walk.scm", "indexed-fast.scm", "compiled.rt"):
        require(digest(root/file) == verdict["sha256"][file], f"changed {file}")
    require(sha256(program.encode()).hexdigest() == verdict["sha256"]["Lib.antt"], "changed spec")
    require(len(verdict["audit"]) == 11 and all(a.endswith("axioms: none")
            for a in verdict["audit"].values()), "incomplete Rattle audit")

    rust = json.loads((root/"rust.json").read_text())
    require(rust["terms"] == digest(root/"terms.antt") and rust["cases"] == len(values) and
            rust["equations"] == digest(root/"checked.antt"), "wrong Rust workload")
    builds = defaultdict(dict)
    for r in rows(root/"build.tsv"):
        builds[r["name"]][int(r["round"])] = sum(int(r[f]) for f in ("mix_ns", "lower_ns", "chez_ns"))
    trials = defaultdict(dict)
    for r in rows(root/"scheme.tsv"):
        label = f"{r['name']}-{r['n']}"
        require(int(r["value"]) == values[label], "changed result")
        group = trials[label, r["mode"]]
        index = int(r["round"])
        require(index not in group and int(r["count"]) > 0, "invalid batch")
        group[index] = (int(r["cpu_ns"])/int(r["count"]), int(r["wall_ns"])/int(r["count"]))
    require(len(trials) == 57 and len(rust["probes"]) == 18, "unexpected benchmark matrix")
    print("Median microseconds per call. Scheme CPU, Scheme elapsed, then Rust nf elapsed.")
    print("name      size     interp        mix    lowered   ratio    interp        mix    lowered        nf")
    for name in NAMES:
        require(set(builds[name]) == set(range(9)), "missing compile samples")
        for n in SIZES:
            label = f"{name}-{n}"
            nf = rust["probes"][label]
            require(nf["value"] == values[label] and len(nf["ns"]) == 11 and
                    median(nf["ns"][1:]) == nf["warm_median_ns"], "wrong normalization samples")
            groups = [trials[label, mode] for mode in MODES]
            require(all(set(g) == set(range(12)) for g in groups), "incomplete samples")
            cpu, wall = [[median(s[i] for s in g.values())/1000 for g in groups] for i in (0, 1)]
            print(f"{name:9} {n:4} " + "".join(f"{t:11.3f}" for t in cpu)
                  + f" {cpu[0]/cpu[1]:6.2f}x" + "".join(f"{t:11.3f}" for t in wall)
                  + f" {nf['warm_median_ns']/1000:9.3f}")
    for n in SIZES:
        group = trials[f"indexed-{n}", "project"]
        require(set(group) == set(range(12)), "missing projection samples")
        print(f"indexed {n} projected head, {median(s[0] for s in group.values()):.2f} ns CPU")
    print("Median CPU microseconds for Mixie compilation, lowering and Chez eval combined")
    print("  ".join(f"{n} {median(builds[n].values())/1000:.1f}" for n in NAMES))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=HERE/"results")
    review(parser.parse_args().path)
