"""Compile the inventory and replay B1 golden fixtures with production MIR."""
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "out/sol/bootstrap-inventory"
COMPILER = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
CORE = Path(os.environ.get("RATTLE_ROOT", ROOT.parent / "rattle")).resolve() / "rattle/library/core/src/lib.rt"


def run(step, crate, filename, *args):
    subprocess.run([COMPILER, step, "--crate-name", crate, "--library-crates", "core",
                    "--threads", "3", "--output", OUT / filename, *args], check=True)


def harness():
    fixture = json.loads((HERE.parent / "semantics/fixtures.json").read_text())
    lines = ["use inventory::{Insn, execute};", "", "fn main() -> u8 {"]
    for i, case in enumerate(fixture["cases"], 1):
        program = case["program"]
        if program not in ("effectful", "late_refusal", "loop") or case["expected"]["code"] == 1:
            continue
        read_base, read_len = case["read"]
        write_base, write_len = case["write"]
        old = dict(case["arena"])
        read = [old.get(read_base + j, 0) for j in range(read_len)]
        # Include a sentinel on each side of the mutable range.
        output = [old.get(write_base + j, 0) for j in range(-1, write_len + 1)]
        code = []
        for op, *args in fixture["images"][program]["code"]:
            fields = ", ".join(map(str, args))
            code.append(f"Insn::{op.title()}" + (f"({fields})" if args else ""))
        expected = case["expected"]
        result = output.copy()
        result[1:1 + expected["written"]] = expected["output"]
        lines += [
            f"    // {case['name']}",
            "    {",
            f"        let mut output: [u64; {len(output)}] = {output};",
            f"        let (status, value, written) = execute(&[{', '.join(code)}], &{read},",
            f"            &mut output[1..{write_len + 1}], {case['dynamic'][0]}, {case['steps']});",
            f"        if status != {expected['code']} || value != {expected['value']} || written != {expected['written']} {{ return {i}; }}",
        ]
        for j, word in enumerate(result):
            lines.append(f"        if output[{j}] != {word} {{ return {i}; }}")
        lines.append("    }")
    return "\n".join(lines + ["    0", "}", ""])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for step, ext in (("interface", "rti"), ("mir", "mir")):
        run(step, "core", f"core.{ext}", CORE)
    for step, ext in (("interface", "rti"), ("mir", "mir")):
        run(step, "inventory", f"inventory.{ext}", "--interface", OUT / "core.rti", HERE / "execute.rt")
    run("mir", "gaps", "gaps.mir", "--interface", OUT / "core.rti", HERE / "gaps.rt")
    source = OUT / "cases.rt"
    source.write_text(harness())
    run("mir", "cases", "cases.mir", "--interface", OUT / "core.rti",
        "--interface", OUT / "inventory.rti", source)
    run("interpret", "cases", "result.txt", OUT / "core.mir", OUT / "inventory.mir", OUT / "cases.mir")
    if (OUT / "result.txt").read_text().splitlines()[0] != "returned 0":
        raise RuntimeError(f"golden fixture mismatch in {OUT / 'result.txt'}")
    print(OUT)


if __name__ == "__main__":
    main()
