"""Count successful definition-body reads, with identical stock judgments required."""
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "replication"), str(HERE.parents[1] / "reuse")]
from definitions import BASE, project, require, command
from store import digest
from run import CLAIMS, PROJECT, IMPORTS, setup, definitions, sha

CONTROL = """from Prim.Native.Nat use ℕ
from std.Path use ◌≡◌, refl
abbrev pub left : ℕ
left = 42
abbrev pub right : ℕ
right = 42
pub check : CHOICE ≡ 42
check = refl
"""


def read_counts(text):
    counts, ids = {}, set()
    for line in text.splitlines():
        require(line.startswith("READS "), f"unmapped read or diagnostic: {line[:160]}")
        _, index, n, name = line.split(" ", 3)
        require(name and name not in counts and int(index) not in ids and int(n) > 0,
                "invalid read counter")
        counts[name] = int(n)
        ids.add(int(index))
    require(counts, "probe produced no observations")
    return dict(sorted(counts.items(), key=lambda p: (-p[1], p[0])))


def replay(binary, source, cache, names):
    command("antt", "check", "-j", "1", source.parent, cache=cache)
    flags = [x for name in names for x in ("--show", name)]

    def check(exe, kernel):
        result = command(exe, "--allow-native-ext", "nat", "--kernel", kernel,
                         "-j", "1", *flags, cache)
        rows = [s for s in result.stdout.splitlines() if s.startswith("-- it rests on ")]
        require(len(rows) == len(names) and all(s.endswith("; axioms: none") for s in rows)
                and result.stdout.rstrip().endswith("passed"), "failed stock audit")
        return result

    both = check("antt-core", "both")
    stock = check("antt-core", "proved")
    seen = []
    for _ in range(2):
        diagnostic = check(binary, "proved")
        require(stock.stdout == diagnostic.stdout, "diagnostic judgment drift")
        seen.append(read_counts(diagnostic.stderr))
    require(seen[0] == seen[1], "inconsistent counts")
    return dict(source=digest(source), claims=names, stock=sha(both.stdout.replace(str(cache), "CACHE").encode()),
                proved=sha(stock.stdout.replace(str(cache), "CACHE").encode()), reads=seen[0])


def report(build, work):
    work.mkdir(parents=True)
    binary = build / "count-reads"
    record = dict(pins=json.loads((build / "pins.json").read_text()),
                  binaries={name: digest(Path(shutil.which(name))) for name in ("antt", "antt-core")},
                  diagnostic=digest(binary), controls={})
    for choice, other in (("left", "right"), ("right", "left")):
        root = work / choice
        project(root, "Lookup")
        source = root / "src/Lib.antt"
        source.write_text(CONTROL.replace("CHOICE", choice))
        row = replay(binary, source, root / "cache", ["Lookup.check"])
        print(choice, {k: v for k, v in row["reads"].items() if k.startswith("Lookup.")}, flush=True)
        require("Lookup." + choice in row["reads"] and "Lookup." + other not in row["reads"],
                "name control failed")
        record["controls"][choice] = row
    producer = work / "producer"
    producer.mkdir()
    text = (BASE / "producer7/Simulation.antt").read_text()
    source, cache, _ = setup(producer, definitions() + [text])
    source.write_text(IMPORTS + source.read_text())
    row = replay(binary, source, cache, [PROJECT + "." + claim for claim in CLAIMS])
    record["producer"] = row
    counts = row["reads"]
    print("producer", len(counts), sum(counts.values()), list(counts.items())[:12],
          "successors", counts.get(PROJECT + ".successors", 0))
    (work / "reads.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    report(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
