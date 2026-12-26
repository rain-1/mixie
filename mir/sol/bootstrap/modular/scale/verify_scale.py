"""Recompute the evidence and both decision tests. No proof decisions are cached."""
import json

import costs
import evidence
import review
from calibrate import combine
from workload import HERE, digest, require, key, deep, roots, PROJECTS, NAMES


def unique(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, "duplicate JSON field")
        result[name] = value
    return result


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def check_pins(pins):
    require(combine(pins["graphs"]) == pins, "changed protocol")
    separate = pins["graphs"]["separate"]
    require(len(set(NAMES)) == 24 and set(separate["files"]) == set(PROJECTS), "root drift")
    for group, records in ((roots.ROOTS, read(HERE / "roots.json")),
                           (deep.ROOTS, read(HERE / "deep.json")["roots"])):
        for name in group:
            data = records[name]
            require(key(separate["files"][name]) == data["objects"] and
                    len(separate["files"][name]) == data["modules"] and
                    deep.source_key(deep.BASE / name) == separate["sources"][name],
                    f"stock calibration drift in {name}")
    require(deep.source_key(deep.BASE / "instrtable") == separate["sources"]["instrtable"],
            "instruction table drift")


def verify(base=HERE):
    pins = read(base / "pins.json")
    check_pins(pins)
    trace = base / "results/trace.jsonl"
    rows = [json.loads(line, object_pairs_hook=unique) for line in trace.read_text().splitlines()]
    evidence.validate(rows, pins)
    report = costs.summarize(rows)
    require(report == read(base / "results/summary.json"), "summary drift")
    other = review.scale(review.read(trace))
    require(other["cold_joint_over_separate_cpu"] == report["batching"]["cpu_ns"]["median_ratio"]
            and other["staged_over_joint_trace_cpu"] ==
            report["specialization"]["trace"]["cpu_ns"]["median_ratio"]
            and other["scale_cpu_pass"] == report["specialization_gate"]["scale_cpu_pass"],
            "independent scale calculations disagree")
    trial = base / "independent"
    samples = review.read(trial / "samples.jsonl")
    require(len(samples) == 12 and samples[0]["protocol"] == digest(trial / "PROTOCOL.md"),
            "independent protocol mismatch")
    receipts = read(trial / "evidence.json")
    require(len(receipts["original_statements"]) == 19 and len(receipts["arms"]) == 9,
            "missing independent claims")
    for row in samples[1:10]:
        staged = row["arm"] == "residual"
        info = receipts["arms"][str(row["round"]) + "-" + row["arm"]]
        require(info["audited_claims"] == 19 + int(staged) and row["modules"] == 147 and
                row["items"] == (["10386"] if staged else ["10383"]), "independent audit drift")
    independent = review.independent(samples)
    for result in samples[-2:]:
        metric = independent[result["metric"]]
        require(abs(float(result["median_gain"]) - metric["median_savings"]) < 1e-12,
                "changed independent gain")
    passed = other["scale_cpu_pass"] and independent["repeatable"]
    print("PASS 64 scale events and 9 independent joint checks. Specialization gate:",
          "met" if passed else "unmet")


if __name__ == "__main__":
    verify()
