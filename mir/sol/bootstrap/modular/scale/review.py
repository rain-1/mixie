"""Recompute the paired CPU results and independent repeatability from raw rows."""
from fractions import Fraction
import json
from pathlib import Path
from statistics import median
import sys

EVENTS = ("cold", "restart", "proof", "offsets", "common")
MODES = ("separate", "a", "staged", "aa")
ARMS = ("stock-a", "stock-b", "residual")


def read(path):
    return [json.loads(line, parse_float=Fraction) for line in path.read_text().splitlines()]


def scale(rows):
    expected = [(i, mode, event) for i in range(4) for mode in MODES
                for event in (EVENTS[:1] if mode == "separate" else EVENTS)]
    if [(r["round"], r["mode"], r["event"]) for r in rows] != expected:
        raise ValueError("unexpected scale row order or coverage")
    cpu = {key: r["cpu_ns"] for key, r in zip(expected, rows)}
    if any(type(n) is not int or n <= 0 for n in cpu.values()):
        raise ValueError("scale CPU values must be positive integers")
    cold, trace = [], []
    for i in range(4):
        cold.append(Fraction(cpu[i, "a", "cold"] + cpu[i, "aa", "cold"],
                             2 * cpu[i, "separate", "cold"]))
        total = {m: sum(cpu[i, m, event] for event in EVENTS) for m in MODES[1:]}
        trace.append(Fraction(2 * total["staged"], total["a"] + total["aa"]))
    return dict(cold_joint_over_separate_cpu=float(median(cold)),
                staged_over_joint_trace_cpu=float(median(trace)),
                scale_cpu_pass=median(trace) <= Fraction(9, 10))


def independent(rows):
    samples = [r for r in rows if "arm" in r]
    expected = [(i, arm) for i in range(3) for arm in ARMS[i:] + ARMS[:i]]
    if [(r["round"], r["arm"]) for r in samples] != expected:
        raise ValueError("unexpected independent sample order or coverage")
    indexed = dict(zip(expected, samples))
    result = {}
    for metric in ("cpu_s", "wall_s"):
        gains, gaps = [], []
        for i in range(3):
            a, b, residual = (Fraction(indexed[i, arm][metric]) for arm in ARMS)
            if min(a, b, residual) <= 0:
                raise ValueError("independent timing must be positive")
            mean = (a + b) / 2
            gains.append((mean - residual) / mean)
            gaps.append(abs(a - b) / mean)
        result[metric] = dict(median_savings=float(median(gains)),
                              savings=list(map(float, gains)),
                              stock_gaps=list(map(float, gaps)),
                              repeatable=all(g > gap for g, gap in zip(gains, gaps)))
    result["repeatable"] = all(result[m]["repeatable"] for m in ("cpu_s", "wall_s"))
    return result


if __name__ == "__main__":
    base = Path(sys.argv[1])
    scaled = scale(read(base / "results/trace.jsonl"))
    other = independent(read(base / "independent/samples.jsonl"))
    print(json.dumps(dict(scale=scaled, independent=other,
                          adoption_pass=scaled["scale_cpu_pass"] and other["repeatable"]),
                     indent=2))
