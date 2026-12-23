#!/usr/bin/env python3
"""Specialize the rustc MIR used by the proved kernel's literal validator."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import re


@dataclass(frozen=True)
class Rust:
    text: str


def require(condition, message):
    if not condition:
        raise ValueError(message)


def blocks(mir, name, signature):
    body = re.search(rf"^fn {re.escape(name)}\({re.escape(signature)} \{{\n(.*?)^\}}$",
                     mir, re.M | re.S)
    require(body, f"missing expected MIR function {name}")
    pattern = r"^    (bb\d+): \{\n(.*?)^    \}"
    found = re.findall(pattern, body[1], re.M | re.S)
    require(found, f"no basic blocks in {name}")
    return {label: [line.strip() for line in code.splitlines()]
            for label, code in found}


def operand(text, env):
    text = re.sub(r"^(copy|move) ", "", text)
    if re.fullmatch(r"_\d+", text):
        return env[text]
    if match := re.fullmatch(r"\(\*(_\d+)\)", text):
        return env[match[1]]
    if match := re.fullmatch(r"\((_\d+)\.([01]): (?:bool|usize)\)", text):
        return env[match[1]][int(match[2])]
    if match := re.fullmatch(r"const (\d+)_(?:u8|u64|usize)", text):
        return int(match[1])
    if text in {"const true", "const false"}:
        return text == "const true"
    raise ValueError(f"unsupported operand {text}")


def rust(value):
    if isinstance(value, Rust):
        return value.text
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


class Specializer:
    def __init__(self, mir):
        self.scalar = blocks(mir, "is_scalar", "_1: u64) -> bool")
        self.loop = blocks(mir, "all_scalar", "_1: &Vec<u64>) -> ()")
        self.want = blocks(mir, "machine::want", "_1: bool, _2: u8) -> ()")
        self.refuse = blocks(mir, "advice::refuse", "_1: u8) -> ()")
        self.stop = blocks(mir, "advice::stop", "_1: advice::Stop) -> !")
        self.trace = []

    def descend(self, function, env, label="bb0", budget=64):
        require(budget > 0, f"trace exceeded block budget at {label}")
        self.trace.append(f"{function}.{label}")
        code = getattr(self, function)[label]

        def read(text):
            return operand(text, env)

        def jump(target):
            return self.descend(function, env.copy(), target, budget - 1)

        def branch(value, yes, no):
            if isinstance(value, bool):
                chosen = yes if value else no
                self.trace.append(f"  static branch {rust(value)} -> {chosen}")
                return jump(chosen)
            require(isinstance(value, Rust), f"expected boolean, got {value}")
            self.trace.append(f"  branch {value.text}: {yes} / {no}")
            good, bad = jump(yes), jump(no)
            return f"if {value.text} {{\n{indent(good)}\n}} else {{\n{indent(bad)}\n}}"

        for line in code:
            if re.fullmatch(r"Storage(Live|Dead)\(_\d+\);", line):
                continue
            if line == "return;":
                return rust(env["_0"] if function == "scalar" else True)
            if match := re.fullmatch(r"goto -> (bb\d+);", line):
                return jump(match[1])
            if match := re.fullmatch(r"switchInt\((.+)\) -> \[0: (bb\d+), otherwise: (bb\d+)\];", line):
                return branch(read(match[1]), match[3], match[2])
            if match := re.fullmatch(r'assert\(!(.+?), "attempt to compute .* -> \[success: (bb\d+), unwind continue\];', line):
                require(read(match[1]) is False, "unresolved or failing overflow assertion")
                self.trace.append("  index increment does not overflow")
                return jump(match[2])
            if match := re.fullmatch(r"(_\d+) = (.+);", line):
                dest, rhs = match.groups()
                if op := re.fullmatch(r"(Lt|AddWithOverflow)\((.+), (.+)\)", rhs):
                    left, right = read(op[2]), read(op[3])
                    if op[1] == "Lt":
                        env[dest] = (left < right if isinstance(left, int) and isinstance(right, int)
                                     else Rust(f"{rust(left)} < {rust(right)}"))
                    else:
                        # The workspace's pinned x86_64 rustc has a 64-bit usize.
                        require(isinstance(left, int) and isinstance(right, int), "dynamic overflow")
                        total = left + right
                        env[dest] = (total % 2**64, total >= 2**64)
                elif call := re.fullmatch(r"(.+)\((.*)\) -> \[return: (bb\d+), unwind continue\]", rhs):
                    name, args, target = call.groups()
                    values = [read(arg) for arg in args.split(", ")]
                    if name == "Vec::<u64>::len":
                        env[dest] = len(values[0])
                        self.trace.append(f"  vector length = {env[dest]}")
                    elif name == "<Vec<u64> as Index<usize>>::index":
                        vector, index = values
                        require(0 <= index < len(vector), "MIR vector index out of bounds")
                        env[dest] = vector[index]
                        self.trace.append(f"  vector[{index}] = {rust(env[dest])}")
                    elif name == "is_scalar":
                        env[dest] = Rust(f"scalar({rust(values[0])})")
                    elif name == "machine::want":
                        condition, kind = values
                        require(self.refusal(kind), "unexpected refusal behavior")
                        self.trace.append(f"  {condition.text} gates continuation; otherwise Stop::No({kind})")
                        return f"if {condition.text} {{\n{indent(jump(target))}\n}} else {{\n    false\n}}"
                    else:
                        raise ValueError(f"unsupported call {name}")
                    return jump(target)
                else:
                    env[dest] = read(rhs)
                continue
            raise ValueError(f"unsupported MIR in {function}.{label}: {line}")
        raise ValueError(f"missing terminator in {function}.{label}")

    def refusal(self, kind):
        # Interpret this exact wrapper and refusal constructor. The standard
        # runtime unwind primitive is outside the MIR subset.
        require(self.want == {
            "bb0": ["switchInt(copy _1) -> [0: bb1, otherwise: bb3];"],
            "bb1": ["_3 = advice::refuse(move _2) -> [return: bb2, unwind continue];"],
            "bb2": ['_4 = core::panicking::panic(const "explicit panic") -> unwind continue;'],
            "bb3": ["return;"],
        }, "machine::want changed")
        require(self.refuse == {"bb0": [
            "StorageLive(_3);",
            "_3 = advice::Stop::No(copy _1);",
            "_2 = advice::stop(move _3) -> unwind continue;",
        ]}, "advice::refuse changed")
        require(self.stop == {
            "bb0": ["StorageLive(_2);", "StorageLive(_3);",
                    "_3 = Box::<advice::Stop>::new(move _1) -> [return: bb1, unwind continue];"],
            "bb1": ["_2 = move _3 as std::boxed::Box<dyn std::any::Any + std::marker::Send> (PointerCoercion(Unsize, Implicit));",
                    "StorageDead(_3);", "_0 = resume_unwind(move _2) -> unwind continue;"],
        }, "advice::stop changed")
        return kind == 19

    def specialize(self):
        scalar = self.descend("scalar", {"_1": Rust("word")})
        check = self.descend("loop", {"_1": (Rust("first"), Rust("second"))})
        return ("// Generated by checker-trace/specialize.py from rustc MIR.\n\n"
                f"fn scalar(word: u64) -> bool {{\n{indent(scalar)}\n}}\n\n"
                f"pub fn check(first: u64, second: u64) -> bool {{\n{indent(check)}\n}}\n")


def indent(text):
    return "\n".join("    " + line for line in text.splitlines())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mir", type=Path)
    parser.add_argument("residual", type=Path)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    specializer = Specializer(args.mir.read_text())
    args.residual.write_text(specializer.specialize())
    args.trace.write_text("\n".join(specializer.trace) + "\n")


if __name__ == "__main__":
    main()
