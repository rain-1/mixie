"""Compile B2 in production Rattle and check its facts against B1 fixtures."""

import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "out/bta2"
COMPILER = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
CORE = Path(os.environ.get("RATTLE_ROOT", ROOT.parent / "rattle")).resolve() / "rattle/library/core/src/lib.rt"
sys.path.insert(0, str(HERE.parent / "semantics"))
from reference import Code, Program, Span, evaluate


def run(step, crate, filename, *args):
    subprocess.run([COMPILER, step, "--crate-name", crate, "--library-crates", "core",
                    "--threads", "3", "--output", OUT / filename, *args], check=True)


def harness():
    code = ["use analysis::{bta_analyze, bta_contexts};", "fn main() -> u8 {"]
    memory = [0] * 65536
    memory[5] = 77
    read, write = Span(5, 1), Span(9, 4)

    def verify(program, static, cases):
        for inputs, expected in cases:
            result = evaluate(program, static, inputs, memory.copy(), read, write, steps=100)
            assert (result.code, result.value) == expected

    def local(index, program, bindings, conditions):
        words = program.to_words()
        pcs = len(program.code)
        stride = 1 + 2 * program.registers
        kinds = [int(value is not None) for value in bindings]
        values = [value or 0 for value in bindings]
        code.extend([
            "    {",
            f"        let image = {words};",
            f"        let mut facts = [88; {stride * pcs}];",
            f"        let mut scratch = [88; {2 * pcs}];",
            f"        let (status, _) = bta_analyze(&image, &{kinds}, &{values},",
            "            &mut facts, &mut scratch, 10000);",
            f"        if status != 0 {{ return {index}; }}",
        ])
        for pc, reg, tag, value in conditions:
            entry = pc * stride
            if reg is None:
                code.append(f"        if facts[{entry}] != {tag} {{ return {index}; }}")
                continue
            at = entry + 1 + 2 * reg
            code.append(f"        if facts[{entry}] != 1 || facts[{at}] != {tag} || "
                        f"facts[{at + 1}] != {value} {{ return {index}; }}")
        code.extend([
            f"        let (budget, _) = bta_analyze(&image, &{kinds}, &{values},",
            "            &mut facts, &mut scratch, 1);",
            f"        if budget != 6 {{ return {index}; }}",
            "    }",
        ])

    loop = Program(("word",), 1, 4, (
        ("static", 1, 0), ("const", 2, 1), ("branch", 0, 3, 5),
        ("add", 3, 3, 2), ("eq", 0, 3, 2), ("branch", 0, 3, 6), ("return", 1),
    ))
    verify(loop, (43,), [((0,), (Code.OK, 43)), ((1,), (Code.OK, 43))])
    local(1, loop, [43], [(3, 1, 1, 43), (3, 3, 0, 0), (6, 1, 1, 43)])

    diamond = Program((), 1, 2, (
        ("branch", 0, 1, 3), ("const", 1, 20), ("jump", 4),
        ("const", 1, 30), ("return", 1),
    ))
    verify(diamond, (), [((0,), (Code.OK, 30)), ((1,), (Code.OK, 20))])
    local(7, diamond, [], [(2, 1, 1, 20), (4, 1, 0, 0)])

    effects = Program((), 0, 2, (
        ("load", 1, 0), ("emit", 1), ("load", 1, 0), ("return", 1),
    ))
    verify(effects, (), [((), (Code.OK, 77))])
    alias = evaluate(effects, (), (), memory, read, read, steps=100)
    assert alias.code == Code.INVALID and memory[5] == 77
    local(2, effects, [], [(1, 1, 0, 0), (3, 1, 0, 0)])

    overflow = Program((), 0, 2, (
        ("const", 0, (1 << 64) - 1), ("const", 1, 1),
        ("add", 0, 0, 1), ("return", 0),
    ))
    verify(overflow, (), [((), (Code.OVERFLOW, 0))])
    local(3, overflow, [], [(2, 0, 1, (1 << 64) - 1), (3, None, 0, 0)])

    recurse = Program(("program", "word"), 1, 2, (
        ("branch", 0, 1, 3), ("call", 1, 0, 1, 1, 0, 1),
        ("return", 1), ("static", 1, 1), ("return", 1),
    ))
    verify(recurse, (recurse, 91), [((0,), (Code.OK, 91)), ((9,), (Code.OK, 91))])
    words = recurse.to_words()
    code.extend([
        f"    let image = {words};",
        "    let mut facts = [0; 25];",
        "    let mut scratch = [0; 20];",
        "    let mut summaries = [0; 2];",
        f"    let (result, _) = bta_contexts(&image, &[0, {len(words)}, 0],",
        "        &[2, 1], &[0, 91], &mut facts, &mut [], &mut scratch, &mut summaries, 10000);",
        "    if result != 0 || summaries[0] != 1 || summaries[1] != 91 { return 4; }",
        "    if facts[10] != 1 || facts[13] != 1 || facts[14] != 91 { return 5; }",
        f"    let (result, _) = bta_contexts(&image, &[0, {len(words)}, 0],",
        "        &[2, 0], &[0, 91], &mut facts, &mut [], &mut scratch, &mut summaries, 10000);",
        "    if result != 0 || summaries[0] != 2 || facts[13] != 0 { return 6; }",
    ])

    return "\n".join(code + ["    0", "}", ""])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for step, ext in (("interface", "rti"), ("mir", "mir")):
        run(step, "core", f"core.{ext}", CORE)
    for step, ext in (("interface", "rti"), ("mir", "mir")):
        run(step, "analysis", f"analysis.{ext}", "--interface", OUT / "core.rti", HERE / "analysis.rt")
    source = OUT / "cases.rt"
    source.write_text(harness())
    run("mir", "cases", "cases.mir", "--interface", OUT / "core.rti",
        "--interface", OUT / "analysis.rti", source)
    run("interpret", "cases", "result.txt", OUT / "core.mir", OUT / "analysis.mir", OUT / "cases.mir")
    result = (OUT / "result.txt").read_text().splitlines()[0]
    if result != "returned 0":
        raise RuntimeError(f"BTA case mismatch: {result}")
    print(result)


if __name__ == "__main__":
    main()
