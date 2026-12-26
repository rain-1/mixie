"""Summarize the precommitted four-round scale experiment."""

from fractions import Fraction
from statistics import median

ROUNDS = range(4)
EVENTS = ("cold", "restart", "proof", "offsets", "common")
MODES = ("separate", "a", "staged", "aa")
METRICS = ("cpu_ns", "wall_ns", "rss_kib", "audit_ns")


def summarize(rows):
    """Return JSON-compatible cost comparisons for a complete set of timings."""
    expected = {
        (round_number, mode, event)
        for round_number in ROUNDS
        for mode in MODES
        for event in (("cold",) if mode == "separate" else EVENTS)
    }
    indexed = {}
    for row in rows:
        key = (row["round"], row["mode"], row["event"])
        if type(row["round"]) is not int or key not in expected or key in indexed:
            raise ValueError(f"unexpected or duplicate timing: {key}")
        for metric in METRICS:
            value = row.get(metric)
            if type(value) is not int or value <= 0:
                raise ValueError(f"{key} requires a positive integer {metric}")
        indexed[key] = row
    if missing := expected - indexed.keys():
        raise ValueError(f"missing timings: {sorted(missing)}")

    def cost(round_number, mode, events, metric):
        values = (indexed[round_number, mode, event][metric] for event in events)
        return max(values) if metric == "rss_kib" else sum(values)

    def compare(events, batching=False):
        result = {}
        medians = {}
        for metric in METRICS:
            ratios, gaps, details = [], [], []
            for round_number in ROUNDS:
                a = cost(round_number, "a", events, metric)
                aa = cost(round_number, "aa", events, metric)
                stock = Fraction(a + aa, 2)
                if batching:
                    ratio = stock / cost(round_number, "separate", events, metric)
                else:
                    ratio = cost(round_number, "staged", events, metric) / stock
                gap = abs(a - aa) / stock
                ratios.append(ratio)
                gaps.append(gap)
                details.append(dict(round=round_number, ratio=float(ratio),
                                    aa_gap=float(gap), win=ratio < 1))
            medians[metric] = median(ratios)
            result[metric] = dict(per_round=details, median_ratio=float(medians[metric]),
                                  median_aa_gap=float(median(gaps)),
                                  wins=sum(detail["win"] for detail in details))
        return result, medians

    batching, _ = compare(("cold",), batching=True)
    specialization = {event: compare((event,))[0] for event in EVENTS}
    specialization["trace"], trace_medians = compare(EVENTS)
    savings = 1 - trace_medians["cpu_ns"]
    minimum = Fraction(1, 10)
    return dict(batching=batching, specialization=specialization,
                specialization_gate=dict(minimum_cpu_savings=float(minimum),
                                         median_trace_cpu_savings=float(savings),
                                         scale_cpu_pass=savings >= minimum))
