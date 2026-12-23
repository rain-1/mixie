"""Generate and validate the reduction-mode edit plan for rustc MIR."""
import argparse
from dataclasses import dataclass
import importlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from direct.build import WORK
from direct.validate import BLOCK, CALL, FUNCTION, SWITCH, project, require

sys.path.insert(0, str(HERE.parent / "specialize"))
from check import emit, runner, Program, SpecializationRequest

sys.path.insert(0, str(HERE.parent / "typed"))
from export import read_graph, validate


@dataclass(frozen=True)
class Site:
    owner: str
    block: int
    edges: tuple
    callee: str | None = None
    identity: int | None = None
    flow: str | None = None


def audit_sites(rows):
    identities = {row["identity"]: row for row in rows}
    for owner in rows:
        mode = owner["mode_slot"]
        for block in owner["blocks"]:
            term = block["terminator"]
            kind = term["kind"]
            if kind == "switch" and mode is not None:
                arms = term["arms"]
                if term["operand"].get("local") == mode + 1 and len(arms) == 1 and arms[0][0] == 0:
                    yield Site(owner["name"], block["pc"], (arms[0][1], term["default"]))
            elif kind == "invoke" and term["callee"] in identities:
                callee = identities[term["callee"]]
                slot = callee["mode_slot"]
                if slot is None:
                    continue
                operand = term["arguments"][slot]
                flow = "dynamic"
                if operand["kind"] == "literal" and type(operand["value"]) is bool:
                    flow = str(operand["value"]).lower()
                elif mode is not None and operand.get("local") == mode + 1:
                    flow = "inherit"
                yield Site(owner["name"], block["pc"], (term["next"], term["unwind"]),
                           callee["name"], callee["identity"], flow)


def version(name, mode):
    if mode is None:
        return name
    module, leaf = name.rsplit("::", 1)
    return f"{module}::mixie{mode}_{leaf}"


def lower(site, mode):
    binding = () if mode is None else ((0, mode),)
    if site.callee is None:
        zero, nonzero = site.edges
        image = Program(("word",), 1, 2, (
            ("static", 1, 0), ("branch", 1, 2, 4),
            ("const", 0, nonzero), ("return", 0),
            ("const", 0, zero), ("return", 0)))
        return SpecializationRequest(image, binding, 100000, 1)
    if site.flow == "dynamic":
        binding = ()
    elif site.flow in ("false", "true"):
        binding = ((0, int(site.flow == "true")),)
    callee = Program(("word",), 1, 3, (
        ("const", 2, site.identity), ("static", 1, 0), ("return", 1)))
    image = Program(("word", "program"), 1, 1, (
        ("call", 0, 1, 0, 1, 0), ("return", 0)))
    return SpecializationRequest(image, (*binding, (1, callee)), 100000, 2)


def predict(site, mode, specializer):
    request = lower(site, mode)
    status, words = specializer(request)
    require(status == 0, f"{site.owner} bb{site.block}: emitter status {status}")
    linked = runner.decode(words)
    require(linked.request == request, "emitter substituted request")
    root = linked.variants[0]
    if site.callee is None:
        instruction = root.program.code[1]
        if instruction[0] == "jump":
            successor = root.program.code[instruction[1]]
            require(successor[0] == "const", "unknown branch successor")
            return ("jump", successor[2]), words
    elif (target := root.targets[0]) is not None:
        callee = linked.variants[target].program
        require(callee.code[0] == ("const", 2, site.identity), "unknown callee identity")
        instruction = callee.code[1]
        if instruction[0] == "const":
            require(instruction[2] in (0, 1), "non-Boolean callee mode")
            return ("call", version(site.callee, instruction[2])), words
    return None, words


ALLOCATIONS = re.compile(r"^alloc\d+ \(size: .*?^}\n\n", re.M | re.S)


def reconstruct(before, policy, edits):
    remaining = dict(edits)
    edited_names = {name for name, _ in edits}

    def body(match):
        name = match[1]
        if match_version := re.fullmatch(r"(.*)::mixie([01])_(\w+)", name):
            base = f"{match_version[1]}::{match_version[3]}"
            require(base in policy, f"unknown placeholder {name}")
        else:
            base = name
            if name not in edited_names:
                return match[0]
        lines = bodies[base].splitlines()
        lines[0] = lines[0].replace(f"fn {base}(", f"fn {name}(", 1)
        block = None
        for index, line in enumerate(lines):
            if found := BLOCK.fullmatch(line):
                block = int(found[1])
            key = name, block
            if key not in remaining:
                continue
            kind, target = remaining[key]
            if kind == "jump" and SWITCH.fullmatch(line):
                lines[index] = f"        goto -> bb{target};"
            elif kind == "call" and (call := CALL.fullmatch(line)):
                lines[index] = line[:call.start(1)] + target + line[call.end(1):]
            else:
                continue
            del remaining[key]
        return "\n".join(lines)

    bodies = {match[1]: match[0] for match in FUNCTION.finditer(before)}
    result = FUNCTION.sub(body, before)
    require(not remaining, f"unmapped edits: {remaining}")
    return result


def compare(directory, specializer=emit, graph=None):
    before = (directory / "before.mir").read_text()
    after = (directory / "kernel.mir").read_text()
    policy = {name: int(slot) for name, slot in
              (line.split() for line in (directory / "policy").read_text().splitlines())}
    _, direct_counts = project(before, after, policy)
    audited = read_graph(directory)
    source = audited if graph is None else json.loads(graph.read_text())
    validate(source, audited)
    edits, records, cache = {}, [], {}

    def emit_cached(request):
        if request not in cache:
            cache[request] = specializer(request)
        return cache[request]

    for site in audit_sites(source["input"]):
        modes = (None, 0, 1) if site.owner in policy else (None,)
        for mode in modes:
            change, words = predict(site, mode, emit_cached)
            caller = version(site.owner, mode)
            if change is not None:
                require((caller, site.block) not in edits, "duplicate edit")
                edits[caller, site.block] = change
            records.append(dict(caller=caller, block=site.block, source_edges=site.edges, edit=change, words=words))
    predicted = reconstruct(before, policy, edits)
    require(ALLOCATIONS.sub("", predicted) == ALLOCATIONS.sub("", after),
            "generated edit plan differs from direct MIR")
    require(len(edits) == sum(direct_counts.values()), "incomplete edit plan")
    return records, direct_counts, len(cache)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--direct", type=Path, default=WORK)
    parser.add_argument("--graph", type=Path)
    parser.add_argument("--emitter", help="Python module exposing emit(request)")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    specializer = importlib.import_module(args.emitter).emit if args.emitter else emit
    records, counts, requests = compare(args.direct, specializer, args.graph)
    if args.output:
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(json.dumps(records) + "\n")
    print(f"{len(records)} projections, {requests} B1 requests: {dict(counts)}")


if __name__ == "__main__":
    main()
