"""Differential replay of generated Rattle functions and their interpreter."""

import json
import os
from pathlib import Path
import subprocess
import sys

from specialize import HERE, INTERPRETER, Program, specialize
from reference import Code, MAX_WORD, Span, WORDS, evaluate

sys.path.insert(0, str(HERE.parent / "linked"))
from importer import link, read_unit, walk

ROOT = HERE.parents[3]
OUT = ROOT / "out/sol/bootstrap-projection"
COMPILER = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
CORE = Path(os.environ.get("RATTLE_ROOT", ROOT.parent / "rattle")).resolve() / "rattle/library/core/src/lib.rt"


def run(step, crate, filename, *args):
    subprocess.run([COMPILER, step, "--crate-name", crate, "--library-crates", "core",
                    "--threads", "3", "--output", OUT / filename, *args], check=True)


def harness(programs):
    lines = ["use inventory::{Insn, execute};", "use residual::{" + ", ".join(programs) + "};",
             "fn main() -> u8 {"]
    cases = (
        ("guarded_store", 0, [11], 2, 5, Code.OK),
        ("guarded_store", 0, [0], 2, 5, Code.REFUSED),
        ("guarded_store", 0, [0], 2, 3, Code.BUDGET),
        ("guarded_store", 0, [11], 2, 0, Code.BUDGET),
        ("guarded_store", 1, [0, MAX_WORD], 2, 5, Code.OVERFLOW),
        ("guarded_store", 1, [11], 2, 5, Code.BOUNDS),
        ("repeat_store", 0, [], 0, 3, Code.OK),
        ("repeat_store", 1, [], 2, 7, Code.BUDGET),
        ("repeat_store", 1, [], 2, 9, Code.CAPACITY),
        ("double_store", 1, [11, 12], 3, 4, Code.OK),
        ("double_store", 1, [11, 12], 1, 4, Code.CAPACITY),
        ("double_store", 1, [11, 12], 2, 3, Code.BUDGET),
    )
    for index, (name, value, read, capacity, fuel, code) in enumerate(cases, 1):
        program = programs[name]
        memory = [0] * WORDS
        memory[5:5 + len(read)] = read
        before = list(range(111, 113 + capacity))
        memory[14:16 + capacity] = before
        expected = evaluate(program, (), (value,), memory, Span(5, len(read)),
                            Span(15, capacity), steps=fuel)
        assert expected.code == code, (name, expected)
        instructions = ", ".join(
            f"Insn::{op.title()}" + (f"({', '.join(map(str, args))})" if args else "")
            for op, *args in program.code
        )
        for call in (f"{name}(&{read}", f"execute(&[{instructions}], &{read}"):
            lines += [
                "    {",
                f"        let mut output: [u64; {len(before)}] = {before};",
                f"        let (status, value, written) = {call}, "
                f"&mut output[1..{capacity + 1}], {value}, {fuel});",
                f"        if status != {int(code)} || value != {expected.value} || "
                f"written != {expected.written} {{ return {index}; }}",
            ]
            lines.extend(f"        if output[{slot}] != {word} {{ return {index}; }}"
                         for slot, word in enumerate(memory[14:16 + capacity]))
            lines.append("    }")
    return "\n".join(lines + ["    0", "}", ""]), len(cases)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    programs = {name: Program((), 1, 2, tuple(map(tuple, instructions)))
                for name, instructions in json.loads((HERE / "heldout.json").read_text()).items()}
    sources = [specialize(program, name) for name, program in programs.items()]
    header, _, _ = sources[0].partition("pub fn ")
    residual = OUT / "residual.rt"
    residual.write_text(header + "".join("pub fn " + source.split("pub fn ", 1)[1] for source in sources))
    cases = OUT / "cases.rt"
    source, count = harness(programs)
    cases.write_text(source)
    for step, ext in (("interface", "rti"), ("mir", "mir")):
        run(step, "core", f"core.{ext}", CORE)
    for name, path in (("inventory", INTERPRETER), ("residual", residual)):
        for step, ext in (("interface", "rti"), ("mir", "mir")):
            run(step, name, f"{name}.{ext}", "--interface", OUT / "core.rti", path)
    core = read_unit(OUT / "core.mir")
    inventory = link([core, read_unit(OUT / "inventory.mir")], "inventory::execute")
    residual_unit = read_unit(OUT / "residual.mir")

    def operations(table):
        return {f"{node.wire_type}.{node.kind}" for item in table.functions.values()
                for node in walk(item.value)}

    assert "Rvalue.VariantOf" in operations(inventory)
    assert any(item.name == "inventory::Insn" for item in inventory.declarations.values())
    for name, program in programs.items():
        table = link([core, residual_unit], f"residual::{name}")
        assert "Rvalue.VariantOf" not in operations(table)
        assert all(item.name != "inventory::Insn" for item in table.declarations.values())
        entry = table.functions[table.entry]
        dynamic_comparisons = 0
        for node in walk(entry.value):
            if node.wire_type == "Rvalue" and node.kind == "Binary":
                operator, ty, left, right = node.fields
                if (operator.kind == "Ne" and ty.kind == "Int" and ty.fields[0].kind == "U64"
                        and left.kind == "Copy" and right.kind == "Constant" and right.fields[1] == 0):
                    dynamic_comparisons += 1
        assert dynamic_comparisons == sum(op == "branch" for op, *_ in program.code)
    run("mir", "cases", "cases.mir", "--interface", OUT / "core.rti",
        "--interface", OUT / "inventory.rti", "--interface", OUT / "residual.rti", cases)
    run("interpret", "cases", "result.txt", *(OUT / f"{name}.mir"
                                             for name in ("core", "inventory", "residual", "cases")))
    result = (OUT / "result.txt").read_text().splitlines()[0]
    if result != "returned 0":
        raise RuntimeError(f"MIR fixture replay: {result}")
    run("build", "cases", "cases.elf", "--unproved", f"core={CORE}",
        f"inventory={INTERPRETER},core", f"residual={residual},core",
        f"cases={cases},core,inventory,residual")
    subprocess.run([OUT / "cases.elf"], check=True, timeout=30)
    print(f"{count} cases agree with the reference in production MIR and native execution.")
    print("Linked MIR has eliminated opcode discrimination and retains dynamic comparisons.")


if __name__ == "__main__":
    main()
