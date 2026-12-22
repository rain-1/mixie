"""Read a forward recurrence, ask Rattle for its state, check and compile it."""
import argparse
import ast
import itertools
import os
from pathlib import Path
import sys
import tempfile

import checks
from bench import HERE, THEOREMS, build, words
from proof import Equations, IMPORTS, OPS, index, literal, require

OUT = HERE.parents[1] / "out/recurrence"
RESERVED = {"i", "xs", "end", "min", "max"}
BINARY = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}
OPS_BACK = {v: k for k, v in OPS.items()}


def offset(node):
    match node:
        case ast.Name(id="i"):
            return 0
        case ast.BinOp(left=ast.Name(id="i"), op=ast.Add(), right=ast.Constant(value=n)):
            return index(n)
    raise ValueError("use i or i + a nonnegative literal")


def kind(e):
    if type(e) is int or e[0] in ("head", "call"):
        return int
    if e[0] == "empty":
        return bool
    if e[0] == "if":
        require(kind(e[1]) is bool, "expected Boolean condition")
        result = kind(e[2])
        require(result is kind(e[3]), "incompatible arms")
        return result
    require(kind(e[1]) is kind(e[2]) is int, "expected integer operands")
    return bool if e[0] in ("<", "=") else int


def parse(text):
    functions = ast.parse(text).body
    require(all(isinstance(f, ast.FunctionDef) for f in functions), "expected function definitions")
    names = {f.name for f in functions}
    require(names and len(names) == len(functions) and not names & RESERVED, "invalid function names")
    equations = []
    for fn in functions:
        args = fn.args
        require(not (fn.decorator_list or fn.returns or getattr(fn, "type_params", None) or
                     args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg or args.defaults)
                and len(args.args) == 1 and args.args[0].arg == "i" and not args.args[0].annotation,
                "use def name(i)")
        bindings = {}

        def expr(e):
            match e:
                case ast.Constant(value=n) if type(n) is int:
                    literal(n)
                    return n
                case ast.UnaryOp(op=ast.USub(), operand=ast.Constant(value=n)) if type(n) is int:
                    literal(-n)
                    return -n
                case ast.Name(id=name) if name in bindings:
                    return bindings[name]
                case ast.Subscript(value=ast.Name(id="xs"), slice=i):
                    return ["head", offset(i)]
                case ast.Call(func=ast.Name(id="end"), args=[i], keywords=[]):
                    return ["empty", offset(i)]
                case ast.Call(func=ast.Name(id=name), args=[i], keywords=[]) if name in names:
                    d = offset(i)
                    require(d > 0, "recursive calls must advance by a positive literal")
                    return ["call", [name], d]
                case ast.Call(func=ast.Name(id=name), args=[a, b], keywords=[]) if name in ("min", "max"):
                    return [name, expr(a), expr(b)]
                case ast.BinOp(left=a, op=op, right=b) if type(op) in BINARY:
                    return [BINARY[type(op)], expr(a), expr(b)]
                case ast.Compare(left=a, ops=[op], comparators=[b]):
                    if isinstance(op, ast.Lt):
                        return ["<", expr(a), expr(b)]
                    if isinstance(op, ast.Gt):
                        return ["<", expr(b), expr(a)]
                    if isinstance(op, ast.Eq):
                        return ["=", expr(a), expr(b)]
                case ast.IfExp(test=t, body=y, orelse=n):
                    return ["if", expr(t), expr(y), expr(n)]
            raise ValueError(f"unsupported expression at line {e.lineno}")

        match fn.body:
            case [ast.If(test=test, body=[ast.Return(value=base)], orelse=[]), *rest,
                  ast.Return(value=result)] if base and result:
                require(expr(test) == ["empty", 0], "start with if end(i)")
                seed = expr(base)
                require(type(seed) is int, "base case must be an integer literal")
                for stmt in rest:
                    match stmt:
                        case ast.Assign(targets=[ast.Name(id=name)], value=value):
                            require(name not in RESERVED | names | bindings.keys(), "invalid local binding")
                            bindings[name] = expr(value)
                            kind(bindings[name])
                        case _:
                            raise ValueError("expected single assignments before final return")
                body = expr(result)
                require(kind(body) is int, "expected integer result")
                equations.append([[fn.name], ["if", ["empty", 0], seed, body]])
            case _:
                raise ValueError("expected base case, optional assignments and final return")
    return equations


def decode(node, equations):
    match node:
        case ("lit", ("pos", n)):
            return int(n)
        case ("lit", ("neg", n)):
            return -int(n)
        case ("lit", ("flag", b)) if b in ("true", "false"):
            return b == "true"
        case ("read", "item"):
            return "item"
        case ("read", ("slot", i)):
            return "s" + i
        case ("read", ("ask", i, d)):
            return ["call", equations[int(i)][0], int(d)]
        case ("read", (op, i)) if op in ("head", "empty", "present"):
            return [op, int(i)]
        case ("bin", op, a, b):
            return [OPS_BACK[op], decode(a, equations), decode(b, equations)]
        case ("mux", t, a, b):
            return ["if", decode(t, equations), decode(a, equations), decode(b, equations)]
    raise ValueError(f"unexpected inferred expression {node}")


def infer(text, env):
    equations = parse(text)
    model = Equations(equations)
    source = IMPORTS + words.HEADER + f"""
abbrev table : Table
table = {model.equations()}

abbrev pub rows : List Expr
rows = Rec.observations table

abbrev pub seeds : List Expr
seeds = map lit (Rec.discover table).seed

abbrev pub updates : List Expr
updates = (Rec.discover table).updates
"""
    # Rattle computes the basis and updates. Re-encode these observations
    # in the final certificate and require both equalities by reduction.
    with tempfile.TemporaryDirectory() as work:
        lib = words.project(Path(work), source)
        lib.write_text(source)
        def read(name):
            raw = words.run("antt", "nf", "--whole", lib, name, env=env)
            return [decode(node, equations) for node in words.backend.decode(raw)]
        rows, seed, updates = map(read, ("rows", "seeds", "updates"))
    cases = []
    for n in range(5):
        for xs in itertools.product((-1, 0, 2), repeat=n):
            cases.append(["small", list(xs), checks.source(model, xs, wrap=False)])
    return ["recurrence", text, equations, rows, seed, updates, cases]


def compile_files(paths, references=None):
    sys.setrecursionlimit(30000)
    dests = []
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        for path in paths:
            data = infer(path.read_text(), env)
            if references:
                data[-1].extend(references[path.stem])
            dest = OUT / path.stem
            require(dest not in dests, "duplicate output name")
            plan = build(dest, data, env)
            checks.test(dest / "test.so", plan, data[-1])
            dests.append(dest)
            print(f"{path.name}: {plan.size} inferred slots, {len(data[-1])} examples, {plan.stats}", flush=True)
        words.recheck(cache, dests, extra=(*THEOREMS, "discovered", "basis-ok"))
    for dest in dests:
        words.publish(dest)
        print(dest / "compiled")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path)
    compile_files(parser.parse_args().sources)
