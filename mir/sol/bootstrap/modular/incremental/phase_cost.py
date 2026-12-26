"""Summarize paired incremental benchmark costs without running the workload."""
from collections import defaultdict
from statistics import median


EVENTS = ("cold", "restart", "proof", "offsets", "common")
MODES = ("a", "staged", "aa", "inc", "fast", "ii")
METRICS = ("cpu_ns", "wall_ns", "rss_kib")
COMPARISONS = {
    "persistence": (("inc", "ii"), ("a", "aa")),
    "staged": (("staged",), ("a", "aa")),
    "specialization": (("fast",), ("inc", "ii")),
    "fast_vs_staged": (("fast",), ("staged",)),
    "fast_vs_original": (("fast",), ("a", "aa")),
}
CONTROLS = {
    "stock": (("aa",), ("a",)),
    "incremental": (("ii",), ("inc",)),
}


def _measurements(row):
    metrics = {name: row[name] for name in METRICS}
    phases = dict(row["phases"])
    if (any(type(value) is not int or value <= 0 for value in metrics.values())
            or any(type(value) is not int or value < 0 for value in phases.values())
            or "audit" not in phases or "non_audit" in phases
            or sum(phases.values()) != metrics["cpu_ns"]):
        raise ValueError("invalid metric or phase accounting")
    phases["non_audit"] = metrics["cpu_ns"] - phases["audit"]
    return metrics, phases


def _trace(events):
    metrics = {key: sum(event[0][key] for event in events) for key in METRICS}
    metrics["rss_kib"] = max(event[0]["rss_kib"] for event in events)
    phases = defaultdict(int)
    for _, values in events:
        for key, value in values.items():
            phases[key] += value
    return metrics, phases


def _compare(rounds, candidate, baseline, phase_names):
    def pairs(index, name):
        return [
            tuple(sum(arms[mode][index].get(name, 0) for mode in group) / len(group)
                  for group in (candidate, baseline))
            for arms in rounds
        ]

    metrics = {}
    for name in METRICS:
        values = pairs(0, name)
        scale = 1 if name == "rss_kib" else 1e9
        metrics[name] = {
            "median_ratio": median(left / right for left, right in values),
            "median_delta": median((left - right) / scale for left, right in values),
            "wins": sum(left < right for left, right in values),
        }
    return {
        "metrics": metrics,
        "phase_delta_seconds": {
            name: median((left - right) / 1e9 for left, right in pairs(1, name))
            for name in phase_names
        },
    }


def summarize(rows):
    """Return paired event and whole-trace statistics for complete rounds."""
    indexed = defaultdict(dict)
    phase_names = set()
    for row in rows:
        mode, event = row["mode"], row["event"]
        key = (mode, event)
        current = indexed[row["round"]]
        if mode not in MODES or event not in EVENTS or key in current:
            raise ValueError(f"invalid or duplicate row for {key}")
        current[key] = _measurements(row)
        phase_names.update(current[key][1])
    if not indexed or any(len(round_rows) != len(MODES) * len(EVENTS)
                          for round_rows in indexed.values()):
        raise ValueError("expected complete benchmark rounds")

    result = {"rounds": len(indexed), "events": {}}
    for event in (*EVENTS, "trace"):
        rounds = [
            {mode: (_trace([round_rows[mode, step] for step in EVENTS])
                    if event == "trace" else round_rows[mode, event])
             for mode in MODES}
            for round_rows in indexed.values()
        ]
        block = {
            group: {name: _compare(rounds, *arms, sorted(phase_names))
                    for name, arms in definitions.items()}
            for group, definitions in (("comparisons", COMPARISONS), ("controls", CONTROLS))
        }
        if event == "trace":
            result["trace"] = block
        else:
            result["events"][event] = block
    return result
