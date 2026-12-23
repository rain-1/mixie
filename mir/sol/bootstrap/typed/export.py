"""Export typed verifier control with its exact MIR effect payloads."""

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "mir"))

from direct.graph import table
from direct.validate import BLOCK, FUNCTION, project, require

HEADER = re.compile(r"(\d+) (\w+) \[([^]]*)\] (\[[^]]*\])")
OPERAND = re.compile(r"\((?:(copy|move) (\d+) (\w+)|(literal) (true|false)|(computed) (\w+))\)")
CALL = re.compile(r"\(invoke (\d+) \[(.*)\] (\w+) (\d+) (none|\(some (\d+)\))\)")
SWITCH = re.compile(r"\(switchInt (.+) \[(.*)\] (\d+)\)")
ARM = re.compile(r"\((\d+), (\d+)\)")


def members(text, pattern):
    matches = list(pattern.finditer(text))
    require(", ".join(m[0] for m in matches) == text, f"invalid members: {text}")
    return matches


def operand(match):
    require(match, "invalid operand")
    operation, local, typ, literal, value, computed, other_type = match.groups()
    if operation:
        return dict(kind=operation, local=int(local), type=typ)
    if literal:
        return dict(kind=literal, value=value == "true", type="0")
    return dict(kind=computed, type=other_type)


def terminator(line):
    if match := CALL.fullmatch(line):
        callee, args, result, target, _, cleanup = match.groups()
        return dict(kind="invoke", callee=int(callee),
                    arguments=[operand(m) for m in members(args, OPERAND)],
                    result_type=result, next=int(target),
                    unwind="continue" if cleanup is None else int(cleanup))
    if match := SWITCH.fullmatch(line):
        arg, arms, default = match.groups()
        return dict(kind="switch", operand=operand(OPERAND.fullmatch(arg)),
                    arms=[[int(m[1]), int(m[2])] for m in members(arms, ARM)],
                    default=int(default))
    if match := re.fullmatch(r"\(goto (\d+)\)", line):
        return dict(kind="goto", next=int(match[1]))
    require(line in ("external", "returned", "unwind"), f"unknown terminator: {line}")
    return dict(kind=line)


def restore(row):
    return row["header"] + "".join(block["mir"] for block in row["blocks"]) + row["footer"]


def read_body(root, role, name, text, base, mode, slot):
    suffix = f"{role}.{name.replace('::', '.')}"
    header, *terms = (root / "raw" / suffix).read_text().splitlines()
    control = (root / "typed" / suffix).read_text().splitlines()
    fields = HEADER.fullmatch(header)
    require(fields, f"invalid raw header: {suffix}")
    identity, result, args, access = fields.groups()
    types = [m[0] for m in members(args, re.compile(r"t\d+|0"))]
    uses = json.loads(access)
    if slot is not None:
        require(0 <= slot < len(types) and types[slot] == "0" and slot + 1 not in uses,
                f"{suffix}: invalid eager formal")
    lines = text.splitlines(keepends=True)
    labels = [(i, m[1]) for i, line in enumerate(lines) if (m := BLOCK.fullmatch(line.rstrip("\n")))]
    require(labels and len(labels) == len(terms) == len(control), f"{suffix}: mismatched blocks")
    blocks = []
    ends = [i for i, _ in labels[1:]] + [len(lines) - 1]
    for pc, ((start, label), end, raw, edge) in enumerate(zip(labels, ends, terms, control, strict=True)):
        require(pc == int(label), f"{suffix}: noncanonical block numbering")
        blocks.append(dict(pc=pc, cleanup="(cleanup)" in lines[start],
                           terminator=terminator(raw), control=edge, mir="".join(lines[start:end])))
    row = dict(name=name, identity=int(identity), base=base, mode=mode, mode_slot=slot,
               result_type=result, argument_types=types, access=uses, blocks=blocks,
               header="".join(lines[:labels[0][0]]), footer=lines[-1])
    require(restore(row) == text, f"{suffix}: listing round-trip mismatch")
    return row


def validate_edges(rows, order):
    directory = {row["identity"]: row for row in rows}
    require(len(directory) == len(rows), "duplicate physical identity")
    for row in rows:
        blocks = row["blocks"]
        for block in blocks:
            term = block["terminator"]
            kind = term["kind"]
            edge = "other"
            targets = []
            if kind in ("invoke", "goto"):
                targets.append(term["next"])
            if kind == "goto":
                edge = f'(jump {term["next"]})'
            if kind == "switch":
                arms = term["arms"]
                targets.extend([term["default"], *(pc for _, pc in arms)])
                arg = term["operand"]
                slot = row["mode_slot"]
                if slot is not None and arg.get("local") == slot + 1:
                    require(arg["kind"] == "copy" and arg["type"] == "0"
                            and len(arms) == 1 and arms[0][0] == 0, "unsupported mode switch")
                    edge = f'(branch {arms[0][1]} {term["default"]})'
                else:
                    cases = ", ".join(f"({value}, {pc})" for value, pc in arms)
                    edge = f'(switch [ {cases} ] {term["default"]})'
            if kind == "invoke":
                callee = directory.get(term["callee"])
                args = term["arguments"]
                require(callee, "unresolved internal call")
                require(callee["argument_types"] == [a["type"] for a in args]
                        and callee["result_type"] == term["result_type"], "call type mismatch")
                unwind = term["unwind"]
                cleanup = "none"
                if unwind != "continue":
                    require(0 <= unwind < len(blocks) and blocks[unwind]["cleanup"], "invalid cleanup edge")
                    cleanup = f"(some {unwind})"
                actual = "dynamic"
                callee_slot = callee["mode_slot"]
                if callee_slot is not None:
                    arg = args[callee_slot]
                    if arg["kind"] == "literal":
                        actual = f'(fixed {str(arg["value"]).lower()})'
                    elif row["mode_slot"] is not None and arg.get("local") == row["mode_slot"] + 1:
                        actual = "inherit"
                tag = "none" if callee["mode"] is None else f'(some {str(bool(callee["mode"])).lower()})'
                edge = f'(call {order.index(callee["base"])} {actual} {tag} {term["next"]} {cleanup})'
            if kind in ("returned", "unwind"):
                edge = {"returned": "ret", "unwind": "resume"}[kind]
            require(all(0 <= target < len(blocks) for target in targets), "undefined continuation")
            require(edge == block["control"], f'{row["name"]} bb{block["pc"]}: raw/audit disagreement')


def read_graph(root):
    before = (root / "before.mir").read_text()
    after = (root / "kernel.mir").read_text()
    policy = {name: int(slot) for name, slot in
              (line.split() for line in (root / "policy").read_text().splitlines())}
    order = (root / "order").read_text().splitlines()
    require(len(order) == len(set(order)) and set(policy) <= set(order), "invalid direct order")
    versions = {}
    for name in policy:
        parent, leaf = name.rsplit("::", 1)
        for mode in (0, 1):
            versions[f"{parent}::mixie{mode}_{leaf}"] = (name, mode)

    # Reuse the independent stock/direct comparator and typed-audit projection.
    project(before, after, policy)
    table(before, after, policy, root / "typed")
    image = {"version": 1}
    for role, listing, names in (("input", before, order), ("output", after, [*order, *versions])):
        bodies = {m[1]: m[0] for m in FUNCTION.finditer(listing)}
        rows = []
        for name in names:
            base, mode = versions.get(name, (name, None))
            rows.append(read_body(root, role, name, bodies[name], base, mode, policy.get(base)))
        validate_edges(rows, order)
        image[role] = rows
    return image


def validate(candidate, original):
    """Admit only the exact export from the independently audited snapshots."""
    require(encode(candidate) == encode(original), "export disagrees with audited typed snapshots")


def encode(image):
    return json.dumps(image, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--direct", type=Path, default=ROOT / "out/direct")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(encode(read_graph(args.direct)))
