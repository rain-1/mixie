"""Bind the inventory interpreter's bytecode argument and emit Rattle source."""

from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "semantics"))
from reference import Program

INTERPRETER = HERE.parent / "inventory/execute.rt"
OPCODES = {"branch", "const", "load", "add", "emit", "return", "refuse", "jump"}
ARM = re.compile(r"^            Insn::(\w+)(?:\(([^)]*)\))? => \{([^\n]*?\}|\n.*?^            \})(?:,)?$",
                 re.MULTILINE | re.DOTALL)
LOOP_HEADER = """    while fuel != 0 && pc < code.len() {
        fuel -= 1;
        let insn = code[pc];
        pc += 1;
        match insn {
"""
LOOP_FOOTER = """        }
    }
    if fuel"""


def specialize(program: Program, name: str) -> str:
    """Specialize any validated program within the inventory interpreter ABI."""
    if program.static or program.inputs != 1 or program.registers != 2:
        raise ValueError("the inventory entry requires one input and two registers")
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        raise ValueError("invalid residual function name")
    source = INTERPRETER.read_text()
    shared_start = source.index("fn commit(")
    shared_end = source.index("pub fn execute(")
    entry, dispatch = source[shared_end:].split(LOOP_HEADER)
    arms_text, tail = dispatch.rsplit(LOOP_FOOTER, 1)
    arms = {}
    cursor = 0
    for match in ARM.finditer(arms_text):
        if arms_text[cursor:match.start()].strip():
            raise ValueError("unrecognized interpreter dispatch")
        op, operands, body = match.groups()
        arms[op.lower()] = (operands.split(", ") if operands else (), body[:-1].strip())
        cursor = match.end()
    if arms_text[cursor:].strip() or arms.keys() != OPCODES:
        raise ValueError("unrecognized interpreter dispatch")
    entry = entry.replace("execute(code: &[Insn], ", f"{name}(", 1)
    if not entry.startswith(f"pub fn {name}("):
        raise ValueError("unrecognized interpreter signature")
    lines = ["    while fuel != 0 {", "        fuel -= 1;"]
    for pc, (op, *args) in enumerate(program.code):
        if op not in arms:
            raise ValueError(f"{op} is outside the inventory interpreter")
        params, body = arms[op]
        bindings = dict(zip(params, map(str, args), strict=True))
        specialized = re.sub(r"\b\w+\b", lambda m: bindings.get(m[0], m[0]), body)
        lines.append(f"        {'if' if pc == 0 else 'else if'} pc == {pc} {{")
        if op not in {"jump", "branch", "return", "refuse"}:
            lines.append(f"            pc = {pc + 1};")
        lines.extend("            " + line.strip() for line in specialized.splitlines())
        lines.append("        }")
    lines += ["        else { return (1, 0, 0); }", "    }", "    if fuel" + tail]
    return '#![targets("x86_64-linux")]\n\n' + source[shared_start:shared_end] + entry + "\n".join(lines)
