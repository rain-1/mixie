#!/usr/bin/env python3
"""Measure the stack reservation of the checked Mixie ELF using GNU objdump."""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[4]
IMAGE_SHA256 = "e57a81edf035211dba6eaac10aa6c1bbe58385f09e22773d97e5a01929ad990d"
RETURN_BYTES = 8
SCRATCH_BYTES = 8
BUDGET = 25
OVERFLOW = 0x8540


def require(condition, message):
    if not condition:
        raise ValueError(message)


def disassemble(binary, start, end):
    output = subprocess.check_output(
        ["objdump", "-dw", "-Mintel", f"--start-address={start}",
         f"--stop-address={end}", str(binary)], text=True,
    )
    return [
        (int(addr, 16), instruction.split("#")[0].strip())
        for addr, instruction in re.findall(
            r"^\s*([0-9a-f]+):\t(?:[0-9a-f]{2} )+\s*\t([^\n]+)", output, re.M
        )
    ]


def frame(binary, start, end, entries):
    rows = disassemble(binary, start, end)
    instructions = [instruction for _, instruction in rows]
    opening = re.fullmatch(r"lea\s+rax,\[rsp-(0x[0-9a-f]+)\]", instructions[0])
    require(opening and rows[0][0] == start, f"frame opening at {start:#x}")
    size = int(opening[1], 16)
    normalized = [re.sub(r"\s+", " ", s) for s in instructions]
    require(normalized[1:6] == [
        "cmp rax,r15", f"jl {OVERFLOW:#x}", "mov QWORD PTR [rsp-0x8],rbp",
        "lea rbp,[rsp-0x8]", "mov rsp,rax",
    ], f"guard and stack setup at {start:#x}")
    require(re.fullmatch(r"lea rax,\[rip[+-]0x[0-9a-f]+\]", normalized[6])
            and normalized[7] == "mov QWORD PTR [rbp-0x8],rax",
            f"base address setup at {start:#x}")
    addresses = {address for address, _ in rows}
    calls = []
    epilogue = ["lea rsp,[rbp+0x8]", "mov rbp,QWORD PTR [rbp+0x0]", "ret"]
    for index, (address, _) in enumerate(rows[8:], 8):
        instruction = normalized[index]
        opcode, _, operand = instruction.partition(" ")
        if opcode == "call":
            require(operand == "rax", f"unexpected call at {address:#x}")
            for j in range(index - 1, index - 9, -1):
                target = re.fullmatch(r"lea rax,\[rax\*1\+(0x[0-9a-f]+)\]", normalized[j])
                if target:
                    require(normalized[j - 1] == "mov rax,QWORD PTR [rbp-0x8]"
                            and int(target[1], 16) in entries, f"call target at {address:#x}")
                    calls.append(int(target[1], 16))
                    break
                require(not re.search(r"\b(rax|eax|ax|al|ah)\b", normalized[j]),
                        f"call address overwritten before {address:#x}")
            else:
                raise ValueError(f"unresolved call at {address:#x}")
        elif opcode == "ret":
            require(normalized[index - 2:index + 1] == epilogue, f"return at {address:#x}")
        elif opcode.startswith("j"):
            require(re.fullmatch(r"0x[0-9a-f]+", operand) and int(operand, 16) in addresses
                    and int(operand, 16) >= rows[8][0], f"branch at {address:#x}")
        elif opcode in {"push", "pop", "leave", "enter", "syscall", "int", "int3"}:
            raise ValueError(f"unexpected stack or runtime operation at {address:#x}")
        if re.search(r"\b(rsp|esp|sp|spl|r15|r15d|r15w|r15b)\b", instruction):
            require(instruction in {epilogue[0], "mov QWORD PTR [rsp-0x8],rax",
                                    "mov rdi,QWORD PTR [rsp-0x8]"},
                    f"stack operand at {address:#x}: {instruction}")
        if re.search(r"\brbp\b", instruction):
            bounds = re.findall(r"\[rbp-(0x[0-9a-f]+)\]", instruction)
            require(instruction in epilogue or
                    (bounds and all(int(offset, 16) <= size - 8 for offset in bounds)),
                    f"frame operand at {address:#x}: {instruction}")
    return size, calls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=ROOT / "out/analyzer-native/mixie")
    parser.add_argument("--project", type=Path, default=ROOT / "out/analyzer-native")
    args = parser.parse_args()
    require(hashlib.sha256(args.binary.read_bytes()).hexdigest() == IMAGE_SHA256,
            "ELF differs from the measured image")
    layout = (args.project / "src/Entries3.antt").read_text()
    entries = {int(address): int(fid) for fid, address in re.findall(
        r"function_item \(callee (\d+) C.no_args\)\) (\d+)", layout
    )}
    starts = sorted(entries)
    require([entries[start] for start in starts] == list(range(14)), "missing function entries")
    startup_call = disassemble(args.binary, 0x8522, 0x8527)
    require([(address, instruction.split()) for address, instruction in startup_call]
            == [(0x8522, ["call", f"{starts[-1]:#x}"])],
            "startup call differs")
    sizes = {}
    edges = {}
    print("Function   Entry  Frame  With return address   Calls")
    for start, end in zip(starts, starts[1:] + [0xE5E0]):
        size, calls = frame(args.binary, start, end, entries)
        fid = entries[start]
        sizes[fid] = size + RETURN_BYTES
        edges[fid] = {entries[target] for target in calls}
        targets = ", ".join(map(str, sorted(edges[fid]))) or "-"
        print(f"{fid:8}  {start:#06x}  {size:5}  {sizes[fid]:19}   {targets}")

    upper = sizes[13] + BUDGET * max(sizes.values())
    cost = sizes.copy()
    for _ in range(BUDGET):
        cost = {fid: sizes[fid] + max((cost[child] for child in edges[fid]), default=0)
                for fid in sizes}
    print(f"Maximum frame times depth, with wrapper measured separately: {upper} bytes")
    print(f"Direct call graph, up to {BUDGET} additional callers: {cost[13]} bytes")
    print(f"Mapped stack below startup rsp, including scratch: "
          f"{upper + SCRATCH_BYTES} bytes (frame maximum), "
          f"{cost[13] + SCRATCH_BYTES} bytes (call graph)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"stack check failed: {error}")
