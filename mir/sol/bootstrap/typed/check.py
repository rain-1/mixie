"""Re-read the direct snapshots and exercise rejection at real verifier sites."""

import argparse
from copy import deepcopy
import json
from pathlib import Path

from export import ROOT, encode, read_graph, validate, validate_edges


def row(image, name):
    return next(row for row in image["input"] if row["name"] == name)


def check(original, serialized):
    candidate = json.loads(serialized)
    validate(candidate, original)
    if encode(candidate) != serialized:
        raise ValueError("JSON round-trip is not byte-stable")

    def change_slot(image):
        row(image, "eval::force")["mode_slot"] = 2

    def change_callee(image):
        row(image, "knot::eval_force")["blocks"][1]["terminator"]["callee"] = 0

    def change_operand(image):
        row(image, "eval::force")["blocks"][1]["terminator"]["arguments"][3]["local"] = 5

    def redirect_cleanup(image):
        row(image, "eval::force")["blocks"][1]["terminator"]["unwind"] = 2

    def drop_cleanup_flag(image):
        row(image, "eval::force")["blocks"][11]["cleanup"] = False

    def change_mode_jump(image):
        row(image, "eval::advance")["blocks"][15]["terminator"]["arms"][0][1] = 16

    def change_stack_check(image):
        block = row(image, "knot::eval_force")["blocks"][0]
        if "advice::stack" not in block["mir"]:
            raise ValueError("expected actual stack check")
        block["mir"] = block["mir"].replace("advice::stack", "unchecked")

    edits = (change_slot, change_callee, change_operand, redirect_cleanup,
             drop_cleanup_flag, change_mode_jump, change_stack_check)
    order = [row["name"] for row in original["input"]]
    for edit in edits:
        bad = deepcopy(candidate)
        edit(bad)
        try:
            validate(bad, original)
        except ValueError:
            pass
        else:
            raise ValueError(f"{edit.__name__} passed exact admission")
        # These edits also contradict a typed edge or invalidate its cleanup.
        if edit in (change_callee, change_operand, redirect_cleanup, drop_cleanup_flag, change_mode_jump):
            try:
                validate_edges(bad["input"], order)
            except ValueError:
                continue
            raise ValueError(f"{edit.__name__} passed structural validation")

    for role in ("input", "output"):
        rows = original[role]
        print(f"{role}: {len(rows)} bodies, {sum(len(row['blocks']) for row in rows)} blocks")
    print(f"JSON is byte-stable and all {len(edits)} mutations were rejected")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--direct", type=Path, default=ROOT / "out/direct")
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    check(read_graph(args.direct), args.image.read_text())
