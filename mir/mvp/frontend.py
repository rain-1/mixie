"""Parse Words without evaluating user code. The AST only determines static data."""
import ast
from dataclasses import dataclass

ALU = {ast.Add: 1, ast.Sub: 2, ast.Mult: 3, ast.Mod: 4, ast.BitAnd: 5,
       ast.BitXor: 6, ast.RShift: 7}
TEST = {ast.Lt: 12, ast.LtE: 13, ast.Eq: 14, ast.NotEq: 15}
REGISTERS = 64


def need(test, message):
    if not test:
        raise ValueError(message)


@dataclass(frozen=True)
class Arg:
    value: int = 0
    local: bool = False

    def term(self):
        return f"({'copy' if self.local else 'imm'} {self.value})"


@dataclass(frozen=True)
class Instruction:
    opcode: int
    dst: int = 1
    a: Arg = Arg()
    b: Arg = Arg()
    callee: int = 0
    yes: tuple = ()
    no: tuple = ()
    loop: bool = False


def encode(block):
    tail = "end"
    for ins in reversed(block):
        n = ins.opcode
        if n == -1:
            tail = "leave"
            continue
        args = f"{ins.a.term()} {ins.b.term()}"
        if n < 12:
            header = f"op {n} {ins.dst} {args} {ins.callee}"
        elif ins.loop:
            header = f"while {n} {args} {encode(ins.yes)}"
        else:
            header = f"branch {n} {args} {encode(ins.yes)} {encode(ins.no)}"
        tail = f"({header} {tail})"
    return tail


class Reader:
    def __init__(self, names, fn):
        self.names = names
        args = fn.args
        need(not (fn.decorator_list or fn.returns or args.defaults or args.posonlyargs
                  or args.kwonlyargs or args.kwarg or args.vararg or
                  any(a.annotation for a in args.args)), "unsupported function signature")
        self.reg = {a.arg: i + 1 for i, a in enumerate(args.args)}
        need(len(args.args) == len(self.reg) == 2, "functions take two word arguments")
        need(not (self.reg.keys() & (names.keys() | {"mem"})), "reserved parameter name")
        self.next = 5

    def arg(self, x, live):
        if isinstance(x, ast.Name) and x.id in live:
            return Arg(self.reg[x.id], True)
        if isinstance(x, ast.Constant) and type(x.value) is int and 0 <= x.value < 2**64:
            return Arg(x.value)
        raise ValueError(f"line {x.lineno}: expected a u64 literal or initialized variable")

    def index(self, x, live):
        need(isinstance(x.value, ast.Name) and x.value.id == "mem", "only mem is indexable")
        return self.arg(x.slice, live)

    def assign(self, dst, expr, live):
        arg = lambda x: self.arg(x, live)
        if isinstance(dst, ast.Subscript):
            return Instruction(9, a=self.index(dst, live), b=arg(expr))
        need(isinstance(dst, ast.Name) and dst.id not in self.names and dst.id != "mem",
             "expected local variable or memory cell")
        if dst.id not in self.reg:
            need(self.next < REGISTERS, "too many locals")
            self.reg[dst.id] = self.next
            self.next += 1
        d = self.reg[dst.id]
        if isinstance(expr, ast.BinOp) and type(expr.op) in ALU:
            return Instruction(ALU[type(expr.op)], d, arg(expr.left), arg(expr.right))
        if isinstance(expr, ast.Subscript):
            return Instruction(8, d, self.index(expr, live))
        if isinstance(expr, ast.Call):
            need(isinstance(expr.func, ast.Name) and expr.func.id in self.names and
                 len(expr.args) == 2 and not expr.keywords, "invalid function call")
            return Instruction(10, d, arg(expr.args[0]), arg(expr.args[1]), self.names[expr.func.id])
        return Instruction(0, d, arg(expr))

    def block(self, statements, live, in_loop=False):
        live = set(live)
        out = []
        for pos, s in enumerate(statements):
            if isinstance(s, ast.Assign) and len(s.targets) == 1:
                dst = s.targets[0]
                out.append(self.assign(dst, s.value, live))
                if isinstance(dst, ast.Name):
                    live.add(dst.id)
            elif isinstance(s, (ast.While, ast.If)):
                test = s.test
                need(isinstance(test, ast.Compare) and len(test.ops) == 1, "expected comparison")
                a, b = self.arg(test.left, live), self.arg(test.comparators[0], live)
                op = type(test.ops[0])
                if op in (ast.Gt, ast.GtE):
                    a, b = b, a
                    op = ast.Lt if op == ast.Gt else ast.LtE
                need(op in TEST, "unknown comparison")
                loop = isinstance(s, ast.While)
                need(not loop or not s.orelse, "no while-else")
                yes, ys = self.block(s.body, live, in_loop or loop)
                no, ns = self.block(s.orelse, live, in_loop)
                live = ys & ns
                out.append(Instruction(TEST[op], a=a, b=b, yes=yes, no=no, loop=loop))
            elif isinstance(s, (ast.Return, ast.Break)):
                need(pos == len(statements) - 1, "unreachable statements")
                if isinstance(s, ast.Break):
                    need(in_loop, "break outside loop")
                    out.append(Instruction(-1))
                else:
                    need(s.value is not None, "missing return value")
                    out.append(Instruction(11, a=self.arg(s.value, live)))
            else:
                raise ValueError(f"unsupported statement on line {s.lineno}")
        return tuple(out), live


def parse(text):
    functions = ast.parse(text).body
    need(all(isinstance(f, ast.FunctionDef) for f in functions), "expected function definitions")
    names = {f.name: i for i, f in enumerate(functions)}
    need("main" in names and "mem" not in names and len(names) == len(functions),
         "define main and use distinct, non-reserved function names")
    functions.sort(key=lambda f: f.name != "main")
    names = {f.name: i for i, f in enumerate(functions)}
    program = []
    for fn in functions:
        reader = Reader(names, fn)
        need(isinstance(fn.body[-1], ast.Return), "end each function with return")
        body, _ = reader.block(fn.body, reader.reg)
        program.append((reader.next - 5, body))
    return program
