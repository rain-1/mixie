"""Recompute the trace and fresh-client comparisons from committed observations."""
import json
from pathlib import Path
import sys

from report import read_trace, summarize
from validate import validate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "reuse"))
from definitions import BASE, require
from measure import summary
from store import digest


def verify():
    results = HERE / "results"
    trace = (results / "trace.jsonl").read_text().splitlines(keepends=True)
    validate(trace)
    require(summarize(read_trace(trace)) == json.loads((results / "summary.json").read_text()),
            "development report changed")
    for name in ("results.json", "review.json"):
        verify_fresh(json.loads((HERE / "fresh" / name).read_text()))
    print("PASS 80 independent processes and 48 fresh policy replays accounted for")


def verify_fresh(fresh):
    rows = fresh["rounds"]
    require(len(rows) == 8 and
            {(r["index"], r["kernel"]) for r in rows} ==
            {(i, k) for i in range(4) for k in ("new", "proved")}, "incomplete fresh replay")
    for row in rows:
        mode = "staged" if row["kernel"] == "new" else "offsets"
        require(row["group"] == "fresh" and sorted(row["order"]) == ["a", "aa", mode]
                and row["policy"] == row[mode], "wrong policy")
        for arm in row["order"]:
            require(all(type(row[arm][key]) is int and row[arm][key] > 0
                        for key in ("cpu_ns", "wall_ns", "rss_kib")), "invalid measurement")
    require(fresh["results"] == summary(rows, "policy"), "wrong fresh policy summary")
    require(fresh["inputs"]["linked_client"]["source"] == digest(BASE / "linked/fixtures/client.rt"),
            "changed Rattle client")
    require(fresh["module_sources"] == {k: digest(BASE / f"derive/results/Fast{k}.antt")
                                        for k in ("Take", "Offsets")}, "changed module sources")


if __name__ == "__main__":
    verify()
