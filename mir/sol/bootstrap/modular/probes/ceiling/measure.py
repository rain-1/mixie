"""Calculate the full-sequence CPU ceiling from the RIV-233 trace."""
import json
from pathlib import Path
from statistics import median
import sys

INCREMENTAL = Path(__file__).resolve().parents[2] / "incremental"
sys.path.insert(0, str(INCREMENTAL))
from phase_cost import summarize


def main():
    rows = [json.loads(line) for line in
            (INCREMENTAL / "results" / "trace.jsonl").read_text().splitlines()]
    recorded = summarize(rows)
    if {row["round"] for row in rows} != {0, 1, 2}:
        raise ValueError("expected the three RIV-233 rounds")

    print("Recorded CPU ratios (candidate / baseline, median of paired rounds)")
    for name, result in recorded["trace"]["comparisons"].items():
        print(f"{name:20} {result['metrics']['cpu_ns']['median_ratio']:.4%}")

    gaps = []
    ratios = []
    for round_id in range(3):
        arms = {
            mode: [row for row in rows if row["round"] == round_id
                   and row["mode"] == mode]
            for mode in ("fast", "inc", "ii")
        }
        baseline = sum(row["cpu_ns"] for mode in ("inc", "ii")
                       for row in arms[mode]) / 2
        fast = sum(row["cpu_ns"] for row in arms["fast"])
        prepare = sum(row["phases"]["prepare"] for row in arms["fast"])
        remaining = fast - prepare
        ratios.append(remaining / baseline)
        gaps.append(remaining - 0.9 * baseline)
        print(f"Round {round_id}: baseline {baseline / 1e9:.3f}s, "
              f"fast {fast / 1e9:.3f}s, prepare {prepare / 1e9:.3f}s, "
              f"zero-prepare ratio {ratios[-1]:.4%}, "
              f"gap to 10% savings {gaps[-1] / 1e9:+.3f}s")

    print(f"Median zero-prepare ratio {median(ratios):.4%}, "
          f"savings {1 - median(ratios):.4%}, "
          f"median gap {median(gaps) / 1e9:+.3f}s")


if __name__ == "__main__":
    main()
