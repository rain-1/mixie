"""Summarize paired probe observations and the measured control trials."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median


def summarize(path):
    trials = defaultdict(lambda: defaultdict(dict))
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if row["kind"] == "sample":
            trials[row.get("workload", "self-application")][row.get("pair", row.get("trial"))][row["arm"]] = row

    for workload, pairs in trials.items():
        samples = [row for trial in pairs.values() for row in trial.values()]
        judgments = {row["judgment_sha256"] for row in samples}
        if len(judgments) != 1:
            raise ValueError(f"{path}: different judgments for {workload}")
        print(path.name, workload, f'{samples[0]["checked_items"]:,} items', judgments.pop())
        for arm in pairs[0]:
            times = [trial[arm]["wall_ns"] / 1e9 for trial in pairs.values()]
            print(f"  {arm}: median {median(times):.4f} s, range {min(times):.4f}–{max(times):.4f} s")
        if "stock_a" not in pairs[0]:
            for arm in ("generated", "direct"):
                print(f"  stock less {arm}: " + ", ".join(
                    f'{(trial["stock"]["wall_ns"] - trial[arm]["wall_ns"]) / 1e9:+.4f} s'
                    for trial in pairs.values()))
            continue
        aa = [abs(trial["stock_a"]["wall_ns"] - trial["stock_b"]["wall_ns"]) for trial in pairs.values()]
        stock = median(row["wall_ns"] for row in samples if row["arm"].startswith("stock_"))
        print(f"  combined stock median {stock / 1e9:.4f} s, A/A gaps " +
              ", ".join(f"{gap / 1e6:.2f} ms" for gap in aa))
        for arm in set(pairs[0]) - {"stock_a", "stock_b"}:
            excess = [trial[arm]["wall_ns"] -
                      (trial["stock_a"]["wall_ns"] + trial["stock_b"]["wall_ns"]) / 2
                      for trial in pairs.values()]
            print(f"  {arm} paired wall excess: " +
                  ", ".join(f"{delta / 1e6:+.2f} ms" for delta in excess) +
                  f" (median {median(excess) / stock:+.1%} of stock median)")
        probes = [row for row in samples if row["operations"]]
        if not probes:
            continue
        groups = {
            "normal": ("normal.",), "conversion": ("conversion",),
            "reduce": ("reduce.",), "reduce.eager": ("reduce.eager",),
        }
        groups.update({key: (key,) for key in probes[0]["operations"] if key.startswith(
            ("input.", "kernel.", "arena."))})
        for name, prefixes in groups.items():
            counts, own, shares = [], [], []
            for row in probes:
                selected = [value for key, value in row["operations"].items() if key.startswith(prefixes)]
                counts.append(sum(value["calls"] for value in selected))
                own.append(sum(value["own_ns"] for value in selected))
                shares.append(own[-1] / row["wall_ns"])
            print(f"  {name}: {median(counts):,.0f} calls, {median(own) / 1e6:.2f} ms own, "
                  f"{median(shares):.2%} wall, {max(aa) / median(counts):.1f} ns/call to match max A/A")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path, nargs="+")
    for path in parser.parse_args().samples:
        summarize(path)


if __name__ == "__main__":
    main()
