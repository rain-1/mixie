"""Summarize a completed full dp-test run without rerunning the benchmark."""
import json
from pathlib import Path


def summarize(report):
    changed = {n: v["phases"] for n, v in report.items() if "conditions" in v["phases"]}
    kept = sorted(set(report) - set(changed))
    if not changed:
        return "# No startup steps selected\n"
    totals = {k: sum(p["conditions"][k] for p in changed.values())
              for k in ("cases", "original", "staged", "fewer", "more")}
    old, new = totals["original"], totals["staged"]
    sizes = [sum(p["rendered_bytes"][i] for p in changed.values()) for i in range(2)]
    ties = totals["cases"] - totals["fewer"] - totals["more"]
    lines = ["# Rattle Mixie · Specializing recursive updates", "",
             f"Rattle changed **{len(changed)} of {len(report)}** certified loops. On the changed "
             f"programs, {totals['cases']:,} tier cases ran **{old-new:,} fewer conditions** "
             f"({(old-new)/old:.1%}). {totals['fewer']:,} cases improved, {ties} tied and "
             f"{totals['more']} ran more tests.", "",
             f"The rendered C for these programs grew from {sizes[0]:,} to {sizes[1]:,} bytes "
             f"({sizes[1]/sizes[0]-1:+.1%}). These counts measure work before native optimization. "
             "Timing and binary size can differ.", "",
             "Startup is the number of items handled before the repeating loop. Sites count "
             "conditional expressions in one copy of the repeating update. Executed tests "
             "also include length guards, comparisons and min/max decisions. Each row links to "
             "the generated AnTT certificate. Programs are ranked by total tests saved.", "",
             "| Program | Cases | Startup | Sites | Executed tests | Saved | C bytes |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    def saved(name):
        tests = changed[name]["conditions"]
        return tests["original"] - tests["staged"]
    for name in sorted(changed, key=saved, reverse=True):
        p = changed[name]
        c = p["conditions"]
        a, b = p["rendered_bytes"]
        lines.append(f"| [{name}]({name}/src/Lib.antt) | {c['cases']} | {len(p['startup'])} | "
                     f"{p['before']} → {p['after']} | {c['original']:,} → {c['staged']:,} | "
                     f"{saved(name):,} | {a:,} → {b:,} |")
    lines.extend(["", "## Original loop retained", "", ", ".join(kept), "",
                  "See [proofs, assumptions and reproduction](../../mir/RECURRENCE.md).", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    folder = Path(__file__).resolve().parents[2] / "out/dp"
    (folder / "phases.md").write_text(summarize(json.loads((folder / "report.json").read_text())))
