"""Validate the four-round modular development trace offline."""
import argparse
import json
from pathlib import Path
import re

MODES = ("a", "shared", "aa", "isolated")
EVENTS = ("cold", "restart", "proof", "offsets", "common")
TABLE = {"a": (91, 6), "aa": (91, 6), "shared": (94, 12), "isolated": (93, 10)}
HITS = (set(), {"Take", "Offsets"}, {"Take", "Offsets"}, {"Take"}, set())
SOURCE_GROUPS = {"Take": (0, 0, 0, 0, 1), "Offsets": (0, 0, 0, 1, 2)}
DIGEST = re.compile(r"[0-9a-f]{64}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(obj, names):
    require(type(obj) is dict and obj.keys() == set(names.split()), f"expected fields {names}")
    return obj


def number(value, name, minimum=1):
    require(type(value) is int and value >= minimum, f"invalid {name}")
    return value


def digest(value, name):
    require(type(value) is str and DIGEST.fullmatch(value), f"invalid {name}")
    return value


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"duplicate field {key}")
        obj[key] = value
    return obj


def validate(lines):
    expected = [(r, m, e) for r in range(4) for m in MODES for e in EVENTS]
    cpus = []
    values, labels = {}, {}

    def equal_group(kind, label, value):
        digest(value, kind)
        require(values.setdefault((kind, label), value) == value, f"inconsistent {kind}")
        require(labels.setdefault((kind, value), label) == label, f"unexpected equality in {kind}")

    count = 0
    for count, line in enumerate(lines, 1):
        try:
            require(count <= len(expected), "extra row")
            require(line.endswith("\n"), "unterminated row")
            row = fields(json.loads(line, object_pairs_hook=unique_object),
                         "round mode event cpu cpu_ns wall_ns prep_ns rss_kib ids hits checks statements")
            round_no, mode, event = expected[count - 1]
            require(type(row["round"]) is int and
                    (row["round"], row["mode"], row["event"]) == (round_no, mode, event),
                    f"expected round {round_no}, mode {mode}, event {event}")
            arm, stage = MODES.index(mode), EVENTS.index(event)
            cpu = number(row["cpu"], "CPU assignment", 0)
            if round_no == stage == 0:
                require(not cpus or cpu > cpus[-1], "initial CPUs must be distinct and ascending")
                cpus.append(cpu)
            require(cpu == cpus[(round_no + arm) % len(MODES)], "incorrect CPU rotation")

            promoted = mode in {"shared", "isolated"}
            expected_hits = HITS[stage] if promoted else set()
            hits = row["hits"]
            require(type(hits) is list and all(type(hit) is str for hit in hits) and
                    len(hits) == len(expected_hits) and set(hits) == expected_hits,
                    "incorrect source hits")
            ids = fields(row["ids"], "Take Offsets" if promoted else "")
            for name, value in ids.items():
                equal_group("source key", (name, SOURCE_GROUPS[name][stage]), value)

            cpu_ns = number(row["cpu_ns"], "CPU time")
            number(row["wall_ns"], "wall time")
            accounted = number(row["prep_ns"], "preparation time")
            number(row["rss_kib"], "peak RSS")
            checks = fields(row["checks"], "table codec" if mode == "isolated" else "table")
            ground = "a" if mode == "aa" else mode
            equal_group("signature", ("a", "table"), row["statements"])
            for name, check in checks.items():
                fields(check, "elaboration_ns kernels modules graph")
                modules, laws = TABLE[mode] if name == "table" else (44, 2)
                require(number(check["modules"], "module count") == modules, "incorrect graph size")
                graph_stage = 0 if stage <= 1 or (name == "codec" and stage == 2) else stage
                equal_group("graph", (ground, name, graph_stage), check["graph"])
                accounted += number(check["elaboration_ns"], "elaboration time")
                for kernel in fields(check["kernels"], "new proved").values():
                    fields(kernel, "cpu_ns laws signatures")
                    require(number(kernel["laws"], "law count") == laws, "incorrect kernel law count")
                    equal_group("signature", (ground, name), kernel["signatures"])
                    accounted += number(kernel["cpu_ns"], "kernel CPU time")
            require(accounted <= cpu_ns, "component CPU time exceeds total CPU time")
        except ValueError as exc:
            raise ValueError(f"line {count}: {exc}") from exc
    require(count == len(expected), f"expected {len(expected)} rows, got {count}")
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    try:
        with args.trace.open(encoding="utf-8") as lines:
            count = validate(lines)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{args.trace}: {exc}\n")
    print(f"Validated {count} rows across four rounds.")


if __name__ == "__main__":
    main()
