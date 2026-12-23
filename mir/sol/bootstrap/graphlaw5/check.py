"""Replay the control simulation for frozen self-application closures."""
import argparse
import entry
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(BASE / name) for name in ("selfapply", "freeze")]

from graph import Graph, pack
from importer import decode_unit, link
from machine import Machine
from freeze_store import Store


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def u64(ty):
    return ty.kind == "Int" and ty.fields[0].kind == "U64"


def project(ins):
    """Project machine instructions, auditing the assumptions of the proof."""
    op, *args = ins
    if op in ("Assign", "allocate", "Call"):
        require(args[0] != 0, "write to the bound register")
    if op == "Assign" and args[1].kind == "Binary":
        dst, expr = args
        test, ty, left, right = expr.fields
        if (test.kind in ("Eq", "Ne") and u64(ty)
                and left.kind == "Copy" and right.kind == "Constant"):
            require(u64(right.fields[0]) and 0 <= right.fields[1] < 2**64,
                    "invalid comparison literal")
            return (1 if test.kind == "Eq" else 2, dst, left.fields[0], right.fields[1])
    if op == "branch":
        selector, cases, default = args
        require(selector.kind == "Copy" and cases.keys() == {1}, "nonbinary branch")
        return (3, selector.fields[0], cases[1], default[0])
    if op == "goto":
        return (4, 0, args[0][0], 0)
    if op in ("Return", "Unreachable"):
        return (6, 0, 0, 0)
    return (0, 0, 0, 0)


def successors(pc, row):
    op, _, a, b = row
    if op == 3:
        return (a, b)
    if op == 4:
        return (a,)
    return () if op == 6 else (pc + 1,)


def rows(graph):
    return [tuple(graph[i:i + 4]) for i in range(6, 6 + 4 * graph[1], 4)]


def source_rows(source):
    require(source[:1] == [4] and source[2:4] == [0, 0], "source frame")
    end = 6 + 4 * source[1]
    require(source[1] > 0 and end + (source[5] + 7) // 8 == len(source), "source size")
    payload = pack(source[end:])
    require(all(word == 0 for word in payload[source[5]:]), "source graph padding")
    unit = decode_unit(payload[:source[5]])
    ident = source[4]
    require(unit.functions and unit.functions[0].id == ident, "source entry id")
    machine = Machine(link([unit], unit.functions[0].name))
    require(u64(machine.table.functions[ident].value.fields[1][0]), "invalid entry type")
    for code in machine.code.values():
        for op, *args in code:
            if op == "Call":
                callee = args[1]
                require(callee.kind == "Function" and callee.fields[0] != ident,
                        "call can re-enter the specialized function")
    baseline = list(map(project, machine.code[ident]))
    require(baseline == rows(source), "source graph differs from linked instructions")
    return machine, baseline


def closure_graph(closure, source, operand):
    require(operand and operand[0] in (1, 4), "unsupported operand tag")
    if operand[0] == 4:
        tag, expected = 4, operand
    else:
        slots = operand[1]
        require(0 <= slots <= min(32, len(operand) - 5)
                and len(operand) <= 1024 and all(v == 0 for v in operand[5:5 + slots]),
                "invalid static interpreter signature")
        tag = 2
        expected = [1, 1000000, 1, len(operand), slots, *operand]
        for slot in range(slots):
            expected.extend((slot, 1, 0))
    end = 3 + len(source)
    require(closure[:3] == [5, len(source), len(expected)]
            and closure[end:] == expected, "closure frame or static operand")
    result = closure[3:end]
    require(result[:6] == [*source[:2], 1, tag, *source[4:6]], "bound graph header")
    payload = 6 + 4 * source[1]
    require(result[payload:] == source[payload:], "linked payload changed")
    return result, tag


def edits(baseline, target, tag):
    """Derive the reachable invariant solely from source control."""
    incoming = [set() for _ in baseline]
    for pc, row in enumerate(baseline):
        for successor in successors(pc, row):
            require(0 <= successor < len(baseline), f"invalid control edge at {pc}")
            incoming[successor].add(pc)
    reached, pending = set(), [0]
    comparisons, branches = {}, {}
    while pending:
        pc = pending.pop()
        if pc in reached:
            continue
        reached.add(pc)
        row = baseline[pc]
        op, dst, a, b = row
        expected = row
        if op in (1, 2) and a == 0:
            value = int((tag == b) == (op == 1))
            comparisons[pc] = (op, dst, b, value)
            expected = (5, dst, 0, value)
        if op == 3 and pc > 0 and incoming[pc] == {pc - 1} and pc - 1 in comparisons:
            _, written, _, value = comparisons[pc - 1]
            if written == dst:
                selected = a if value else b
                branches[pc] = (dst, a, b, selected, value)
                expected = (4, 0, selected, 0)
        require(target[pc] == expected, f"invalid live row {pc}")
        pending.extend(successors(pc, expected))
    for pc in set(range(len(baseline))) - reached:
        require(target[pc] == (7, 0, 0, 0), f"invalid pruned row {pc}")
    require(comparisons and branches and len(reached) < len(baseline), "missing rewrite class")
    return comparisons, branches, reached


def check_install(source, result, machine, comparisons, branches, reached):
    """Tie admitted records to the consumer's actual installed instructions."""
    target = Graph(result).machine
    for ident, code in machine.code.items():
        new = target.code[ident]
        require(len(new) == len(code), "changed body length")
        for pc, instruction in enumerate(code):
            installed = new[pc]
            if ident == source[4] and pc in comparisons:
                _, dst, _, value = comparisons[pc]
                require(installed[:2] == ("Assign", dst) and installed[2].kind == "Operand",
                        f"wrong comparison replacement at {pc}")
                literal, = installed[2].fields
                require(literal.kind == "Constant" and literal.fields[0].kind == "Bool"
                        and literal.fields[1] == value, f"wrong installed literal at {pc}")
            elif ident == source[4] and pc in branches:
                require(installed == ("goto", [branches[pc][3]]), f"wrong installed jump at {pc}")
            elif ident == source[4] and pc not in reached:
                require(installed == ("Unreachable",), f"wrong installed prune at {pc}")
            else:
                require(installed == instruction, f"changed retained instruction {ident}:{pc}")


def instances(name, tag, comparisons, branches, reached, target):
    live = f"{name}-live"
    yield f"abbrev {live} : ℕ → Bool"
    tests = " || ".join(f"eqb pc {pc}" for pc in sorted(reached))
    yield f"{live} pc = {tests}"
    yield f"pub {name}-entry : {live} 0 ≡ true\n{name}-entry = refl"
    for pc, row in enumerate(target):
        if pc not in reached:
            lemma = f"{name}-pruned-{pc}"
            yield f"pub {lemma} : {live} {pc} ≡ false\n{lemma} = refl"
            continue
        for edge, successor in enumerate(successors(pc, row)):
            lemma = f"{name}-edge-{pc}-{edge}"
            yield f"pub {lemma} : {live} {successor} ≡ true\n{lemma} = refl"

    for pc, (op, dst, constant, value) in sorted(comparisons.items()):
        lemma = f"{name}-compare-{pc}"
        test = "equal" if op == 1 else "different"
        folded = "true" if value else "false"
        application = f"Store put {pc + 1} {dst} {test} {tag} {constant}"
        yield f"""pub {lemma} : (Store : Type 0) (put : ℕ → Bool → Store → Store)
    (store : Store) → comparison {application} store ≡
      literal Store put {pc + 1} {dst} {folded} store
{lemma} Store put = comparison-step {application} {folded} refl
"""
    for pc, (dst, yes, no, selected, value) in sorted(branches.items()):
        lemma = f"{name}-branch-{pc}"
        folded = "true" if value else "false"
        yield f"""pub {lemma} : (Store : Type 0) (get : ℕ → Store → Bool)
    (put : ℕ → Bool → Store → Store)
    → ((store : Store) → get {dst} (put {dst} {folded} store) ≡ {folded})
    → (store : Store) → branch Store get {dst} {yes} {no} (put {dst} {folded} store) ≡
      jump Store {selected} (put {dst} {folded} store)
{lemma} Store get put readback =
    branch-step Store get put {dst} {yes} {no} {selected} {folded} readback refl
"""


def reject(action, expected):
    try:
        action()
    except ValueError as exc:
        require(expected in str(exc), f"wrong mutation diagnosis: {exc}")
    else:
        raise ValueError(f"mutation passed: {expected}")


def mutations(closure, source, operand, baseline, graph, tag, comparisons, branches, reached):
    compare = next(iter(comparisons))
    branch = next(iter(branches))
    dead = next(pc for pc in range(len(baseline)) if pc not in reached)
    retained = next(pc for pc in sorted(reached) if pc not in comparisons and pc not in branches)
    for pc, field, reason in ((compare, 3, "invalid live row"), (branch, 2, "invalid live row"),
                              (dead, 0, "invalid pruned row"), (retained, 0, "invalid live row")):
        bad = graph.copy()
        bad[6 + 4 * pc + field] ^= 1
        reject(lambda: edits(baseline, rows(bad), tag), reason)

    bad = closure.copy()
    bad[3 + 6 + 4 * source[1]] ^= 1
    reject(lambda: closure_graph(bad, source, operand), "linked payload changed")
    bad = closure.copy()
    bad[-1] ^= 1
    reject(lambda: closure_graph(bad, source, operand), "static operand")

    # A branch with an explicit side entrance cannot use the preceding write.
    bad_source = baseline.copy()
    bad_source[dead] = (4, 0, branch, 0)
    reject(lambda: edits(bad_source, rows(graph), tag), "invalid live row")


def replay(proof, entries):
    frontend = shutil.which("antt")
    kernel = shutil.which("antt-core")
    require(frontend and kernel, "add the AnTT release tools to PATH")
    library = (ROOT.parent / "rattle" / "antt" / "lib").resolve()
    with tempfile.TemporaryDirectory(prefix="graphlaw5-") as work:
        project = Path(work)
        src = project / "src"
        src.mkdir()
        (src / "Lib.antt").write_text("pub mod Control\npub mod Actual\npub mod Entry\n")
        shutil.copyfile(HERE / "Control.antt", src / "Control.antt")
        (src / "Actual.antt").write_text(proof)
        (src / "Entry.antt").write_text((HERE / "Entry.antt").read_text() + entries)
        (project / "antt-project.json").write_text(json.dumps({
            "name": "graphlaw", "mounts": {"std": str(library), "native": str(library / "native")},
            "native-extensions": ["nat"],
        }))
        cache = project / "cache"
        subprocess.run([frontend, "check", "src"], cwd=project, check=True,
                       env={**os.environ, "ANTT_CACHE_DIR": str(cache)})
        claims = ["graphlaw.Control." + name for name in
                  ("lockstep", "retained-step", "comparison-step", "branch-step")]
        claims.extend("graphlaw.Actual." + name for name in re.findall(r"^pub (\S+) :", proof, re.MULTILINE))
        claims.extend("graphlaw.Entry." + name for name in re.findall(r"^pub (\S+) :", entries, re.MULTILINE))
        flags = [value for name in claims for value in ("--show", name)]
        result = subprocess.run(
            [kernel, "--kernel", "both", "--allow-native-ext", "nat", "-j", "3", *flags, str(cache)],
            cwd=project, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        audits = [line for line in result.stdout.splitlines() if line.startswith("-- it rests on ")]
        require(len(audits) == len(claims) and all(line.endswith("; axioms: none") for line in audits),
                "graph axiom audit failed")
        print(f"PASS {len(audits)} graph claims in both kernels, zero axioms")
        require(all(marker in result.stdout for marker in ("kernel: new", "kernel: proved", "passed")),
                "expected both kernels to pass")


        # Challenge the semantic proof after the Python installation checks.
        # Swap the final two mutable slices in just one installed call.
        entry_file = src / "Entry.antt"
        text = entry_file.read_text()
        row, = (line for line in text.splitlines() if line.startswith("cogen-installed = "))
        change, count = re.subn(r"(invoke \d+ \d+ \d+ \d+) (\d+) (\d+)",
                                r"\1 \3 \2", row)
        require(count == 1 and change != row, "missing entry call mutation")
        entry_file.write_text(text.replace(row, change))
        trial = subprocess.run([frontend, "check", "--no-cache", "src"], cwd=project, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        require(trial.returncode == 1 and "cogen-target-call" in trial.stdout
                and "TypeMismatch" in trial.stdout, "swapped mutable slices control failed")
        print("PASS wrong output and scratch order rejected at the call proof")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    require((args.directory / "manifest.json").is_file(), "missing frozen manifest")
    store = Store(args.directory)
    source = store.get("s")
    machine, baseline = source_rows(source)
    entries = []
    proof = ["from Prim.Native.Nat use ℕ\nfrom native.Bool use eqb\n"
             "from std.Bool use Bool, false, true, ◌||◌\n"
             "from std.Path use refl, ◌≡◌\n"
             "from graphlaw.Control use equal, different, comparison, literal, comparison-step, "
             "branch, jump, branch-step\n"]
    for name, operand_name in (("cogen", "s"), ("acc_second", "acc"), ("acc_third", "acc"),
                               ("stack_second", "stack"), ("stack_third", "stack")):
        closure, operand = store.get(name), store.get(operand_name)
        result, tag = closure_graph(closure, source, operand)
        comparisons, branches, reached = edits(baseline, rows(result), tag)
        check_install(source, result, machine, comparisons, branches, reached)
        entries.append(entry.instance(name.replace("_", "-"), machine, Graph(result).machine,
                                      source[4], reached, tag))
        mutations(closure, source, operand, baseline, result, tag, comparisons, branches, reached)
        proof.extend(instances(name.replace("_", "-"), tag, comparisons, branches,
                               reached, rows(result)))
        retained = len(reached) - len(comparisons) - len(branches)
        print(f"{name}: {retained} retained, {len(comparisons)} comparisons, {len(branches)} "
              f"branches, {len(baseline) - len(reached)} pruned; seven mutations rejected",
              flush=True)
    content = "\n".join(proof)
    if " different " not in "".join(proof[1:]):
        content = content.replace("equal, different,", "equal,", 1)
    replay(content, "".join(entries))


if __name__ == "__main__":
    main()
