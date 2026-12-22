"""Small, fail-closed renderer for the emitted Rattle MIR fragment."""
import re

from frontend import need


def decode(text):
    # Parse the pinned AnTT normal form printer. Each argument of an
    # application is atomic or parenthesized. Lists print as infix cons.
    tokens = re.findall(r"\(|\)|∷|[^\s()∷]+", text.replace("RattleLanguage.Syntax.", ""))
    stack = [[]]

    def group(xs):
        if "∷" in xs:
            out, start = [], 0
            for i, x in enumerate(xs):
                if x == "∷":
                    out.append(group(xs[start:i]))
                    start = i + 1
            need(xs[start:] == ["[]"], "improper list")
            return out
        need(xs, "empty application")
        return tuple(xs) if len(xs) > 1 else xs[0]

    for x in tokens:
        if x == "(":
            stack.append([])
        elif x == ")":
            need(len(stack) > 1, "extra closing parenthesis")
            tree = group(stack.pop())
            stack[-1].append(tree)
        else:
            need(re.fullmatch(r"[a-z0-9_]+|∷|\[\]", x), f"unexpected MIR token {x}")
            stack[-1].append(x)
    need(len(stack) == 1, "incomplete normal form")
    tree = group(stack[0])
    need(isinstance(tree, list), "expected list of bodies")
    return tree


def term(x):
    if isinstance(x, list):
        return "[ " + ", ".join(map(term, x)) + " ]"
    if isinstance(x, tuple):
        return "(" + " ".join(map(term, x)) + ")"
    return x


OPS = {("add", "wrapping"): "+", ("sub", "wrapping"): "-", ("mul", "wrapping"): "*",
       ("rem", "strict"): "%", "bit_and": "&", "bit_xor": "^",
       "eq": "==", "ne": "!=", "lt": "<", "le": "<="}


class Render:
    def __init__(self, vm=False):
        self.vm = vm

    def reg(self, i):
        if self.vm:
            return {"0": "mem", "1": "a", "2": "b", "3": "flag", "4": "index", "5": "r[p->dst]"}[i]
        return "mem" if i == "0" else f"v{int(i)}"

    def expr(self, x):
        match x:
            case ("copy", i):
                return self.reg(i)
            case ("operand", value) | ("load", value):
                return self.expr(value)
            case ("constant", ("int", "u64"), n):
                return f"UINT64_C({int(n)})"
            case ("binary", op, ("int", "u64"), left, right):
                a, b = self.expr(left), self.expr(right)
                if op == ("shr", "wrapping"):
                    return f"({a} >> ({b} & 63))"
                return f"({a} {OPS[op]} {b})"
            case ("further", ("deref", ("copy", "0"), ("int", "u64")), index):
                return f"mem[{self.expr(index)}]"
        raise ValueError(f"unsupported expression {x}")

    def body(self, rest, indent="    "):
        lines = []
        while rest != "skip":
            need(isinstance(rest, tuple) and len(rest) == 3 and rest[0] == "seq", "expected seq")
            _, stmt, rest = rest
            inner = indent + "    "
            match stmt:
                case ("assign", dst, rhs):
                    line = f"{self.reg(dst)} = {self.expr(rhs)};"
                case ("store", place, value):
                    line = f"{self.expr(place)} = {self.expr(value)};"
                case ("return", value):
                    line = f"return {self.expr(value)};"
                case ("call", dst, ("function", f, "[]"), [("copy", "0"), a, b]):
                    fn = "interpret(code, p->callee, " if self.vm else f"f{int(f)}("
                    line = f"{self.reg(dst)} = {fn}mem, {self.expr(a)}, {self.expr(b)});"
                case ("cond", pred, yes, no):
                    lines.append(indent + f"if ({self.expr(pred)}) {{")
                    lines.extend(self.body(yes, inner))
                    if no != "skip":
                        lines.append(indent + "} else {")
                        lines.extend(self.body(no, inner))
                    line = "}"
                case ("block", ("seq", ("loop", body), "skip")):
                    lines.append(indent + "for (;;) {")
                    lines.extend(self.body(body, inner))
                    line = "}"
                case ("exit", "1"):
                    line = "break;"
                case _:
                    raise ValueError(f"unsupported statement or residual dispatch {stmt}")
            lines.append(indent + line)
        return lines


C_HEADER = """#include <stdint.h>
typedef uint64_t W;
"""


def native(trees, program):
    need(len(trees) == len(program), "wrong number of residuals")
    sigs = [f"static W f{i}(W *mem, W v1, W v2)" for i in range(len(trees))]
    out = [C_HEADER] + [sig + ";" for sig in sigs]
    for sig, tree, (n, _) in zip(sigs, trees, program):
        out += [sig + " {", "    _Bool v3;", "    W " +
                ", ".join(f"v{j}" for j in range(4, n + 5)) + ";"]
        out.extend(Render().body(tree))
        out.append("}")
    out += ["W compiled(W *mem, W x, W y) { return f0(mem, x, y); }"]
    return "\n".join(out) + "\n"


def vm(handlers):
    need(len(handlers) == 16, "opcode table changed")
    out = ['#include "vm.h"', '#include <stdlib.h>', """
W interpret(const Ins *const *code, unsigned f, W *mem, W x, W y) {
    W r[REGISTERS], index;
    r[1] = x; r[2] = y;
    const Ins *base = code[f], *p = base;
    for (;;) {
        if (p->op == 16) { p = base + p->target; continue; }
        W a = p->ra ? r[p->a] : p->a, b = p->rb ? r[p->b] : p->b;
        _Bool flag;
        switch (p->op) {"""]
    for i, body in enumerate(handlers):
        out.append(f"        case {i}:")
        out.extend(Render(vm=True).body(body, "            "))
        if i >= 12:
            out.append("            if (!flag) { p = base + p->target; continue; }")
        out.append("            break;")
    out.append("""        default: abort();
        }
        ++p;
    }
}
""")
    return "\n".join(out)


def flatten(block):
    rows = []

    def emit(items, exits=None):
        for ins in items:
            pc = len(rows)
            rows.append([ins, 0])
            if ins.opcode == -1:
                exits.append(pc)
            elif ins.loop:
                breaks = [pc]
                emit(ins.yes, breaks)
                rows.append([None, pc])
                for i in breaks:
                    rows[i][1] = len(rows)
            elif ins.opcode >= 12:
                emit(ins.yes, exits)
                if ins.no:
                    jump = len(rows)
                    rows.append([None, 0])
                rows[pc][1] = len(rows)
                if ins.no:
                    emit(ins.no, exits)
                    rows[jump][1] = len(rows)
    emit(block)
    return rows


def bytecode(program):
    out = ['#include "vm.h"']
    for i, (_, body) in enumerate(program):
        out.append(f"static const Ins body{i}[] = {{")
        for ins, target in flatten(body):
            if ins is None or ins.opcode == -1:
                out.append(f"    {{.op=16, .target={target}}},")
            else:
                out.append(f"    {{{ins.opcode}, {ins.dst}, {int(ins.a.local)}, {int(ins.b.local)}, "
                           f"{ins.callee}, {target}, UINT64_C({ins.a.value}), UINT64_C({ins.b.value})}},")
        out.append("};")
    out.append("const Ins *const program[] = {" +
               ", ".join(f"body{i}" for i in range(len(program))) + "};")
    return "\n".join(out) + "\n"
