"""Path-sensitive symbolic execution of successful fragments of Machine.code."""
from dataclasses import dataclass, replace
from hashlib import sha256
from pathlib import Path
import sys

import z3 as z

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "selfapply"))
from graph import Graph, unpack
from machine import OPS, width

LIMIT = 2**64
# Cutpoints and liveness arguments refer to this linked image only.
# The linked image: the build output, or else the committed copy of the same
# bytes. The digest below pins it either way.
image = HERE.parents[3] / "out/sw4/s.bin"
if not image.exists():
    image = HERE.parent / "instrtable/pinned/s.bin"
artifact = image.read_bytes()
if sha256(artifact).hexdigest() != "b123d384fbe714d82b7e675e69585b4f89b07356185c8312b596b3a115d6b560":
    raise ValueError("review the changed producer before reusing its proof cutpoints")
machine = Graph(unpack(artifact)).machine
names = {f.name: ident for ident, f in machine.table.functions.items()}
if len(names) != len(machine.table.functions):
    raise ValueError("ambiguous linked symbols")


def array(name):
    return z.Array(name, z.IntSort(), z.IntSort())


@dataclass(frozen=True)
class Ptr:
    name: str
    offset: object = None


def span(name, length):
    return Ptr(name, 0), length


def possible(conditions):
    s = z.Solver()
    s.set(timeout=10000)
    s.add(*conditions)
    result = s.check()
    if result == z.unknown:
        raise RuntimeError(s.reason_unknown())
    return result == z.sat


def require(conditions, *goals):
    failure = z.simplify(z.Not(z.And(*goals)))
    if z.is_false(failure):
        return
    s = z.Solver()
    s.set(timeout=10000)
    s.add(*conditions, failure)
    result = s.check()
    if result != z.unsat:
        raise AssertionError((failure, s.model() if result == z.sat else s.reason_unknown()))


@dataclass
class State:
    r: dict
    mem: dict
    path: tuple = ()
    calls: tuple = ()
    result: object = None
    # (pc, taken) for every branch on the way here.
    trace: tuple = ()

    def read(self, operand):
        if operand.kind == "Copy":
            return self.r[operand.fields[0]]
        if operand.kind == "Constant":
            return z.IntVal(operand.fields[1])
        raise ValueError(operand)

    def pointer(self, place):
        base, _, projections = place.fields
        p = self.read(base)
        for proj in projections:
            if proj.kind not in ("Further", "Element"):
                raise ValueError(proj)
            p = Ptr(p.name, (0 if p.offset is None else p.offset) + self.read(proj.fields[0]))
        return p

    def load(self, p):
        data = self.mem[p.name]
        return data if p.offset is None else data[p.offset]

    def evaluate(self, expr, terms):
        match expr.kind, expr.fields:
            case "Operand", (a,):
                return self.read(a)
            case "Extract", (a, 0, field):
                return self.read(a)[field]
            case "Construct", (_, 0, items):
                return tuple(map(self.read, items))
            case "AddressOf", (place,):
                return self.pointer(place)
            case "Load", (place,):
                return self.load(self.pointer(place))
            case "StaticPointer", (ident,):
                p = Ptr(f"static-{ident}")
                self.mem[p.name] = machine.statics[ident].get()
                return p
            case "ConstValue", (i,) if terms[i].kind == "Const":
                return z.IntVal(terms[i].fields[0])
            case "Cast", (src, dst, a) if width(src) == width(dst) == 64:
                return self.read(a)
            case "Unary", (op, ty, a) if op.kind == "Not" and ty.kind == "Bool":
                return 1 - self.read(a)
            case "Binary", (op, ty, a, b):
                if op.kind in ("Eq", "Ne", "Lt", "Le", "Gt", "Ge"):
                    return z.If(OPS[op.kind](self.read(a), self.read(b)), 1, 0)
                if ty.kind == "Int" and ty.fields[0].kind == "I32" and op.kind in ("Add", "Sub"):
                    return OPS[op.kind](self.read(a), self.read(b))
                if width(ty) == 64 and op.kind in ("Add", "Sub", "Mul") and op.fields[0].kind == "Strict":
                    # Exact on every non-trapping execution. Do not assume bounds to prune paths.
                    return OPS[op.kind](self.read(a), self.read(b))
                if op.kind == "Div" and width(ty) == 64:
                    return self.read(a) / self.read(b)
        raise ValueError(expr)

    def invoke(self, name, args):
        """Summarize pure operations. Record effectful calls as ordered events.

        A segment checks local stores and call arguments. Separate proofs
        handle callee stores. Their composition requires the frame argument
        in README.md, including the absence of reads of stale locations.
        """
        if name == "core::slice::impl-RefSlice-a-T-3::len":
            return args[0][1]
        if name == "core::num::unsigned::arithmetic::impl-u64::overflowing_add":
            total = args[0] + args[1]
            return total % LIMIT, z.If(total >= LIMIT, 1, 0)
        if name == "core::slice::index::impl-SliceIndex-a-T-for-Range-usize::index":
            (lo, hi), (p, _) = args
            return Ptr(p.name, p.offset + lo), hi - lo
        if name == "core::slice::impl-MutSlice-a-T::split_at_mut":
            ((p, n), k) = args
            return (p, k), (Ptr(p.name, p.offset+k), n-k)
        if name in ("core::slice::index::impl-SliceIndex-a-T-for-RangeTo-usize::index",
                    "core::slice::index::impl-SliceIndex-a-mut-T-for-RangeTo-usize::index"):
            return args[1][0], args[0][0]
        if name == "core::slice::index::impl-SliceIndex-a-mut-T-for-RangeFrom-usize::index":
            (k,), (p, n) = args
            return Ptr(p.name, p.offset+k), n-k
        if name == "emitter::image_length":
            require(self.path, args[1] == 5)
            return self.mem[args[0][0].name][args[0][0].offset+3]
        if name in ("projection::copy_words", "template::prepare", "projection::bind",
                    "optimizer::specialize", "analysis::analyze"):
            self.calls += ((name, args),)
            if name == "projection::copy_words":
                return z.IntVal(0)
            if name == "optimizer::specialize":
                return z.IntVal(0), args[1][1]-3
            if name == "template::prepare":
                return z.IntVal(0), 5 + args[0][1] + 3*z.Int("slots")
            return z.IntVal(0), z.Int("remaining")
        if name == "emitter::rewrite::classify":
            live, op, known = args
            return z.If(z.And(live != 0, known == 1, z.Or(op == 1, op == 7)), op, 0)
        if name == "emitter::rewrite::select":
            return z.If(args[0] != 0, args[1], args[2])
        if name in ("emitter::append", "analysis::merge", "analysis::bta_analyze", "template::compile",
                    "emitter::emit_linked", "emitter::initialize", "emitter::charge"):
            self.calls += ((name, args),)
            if name == "analysis::merge":
                return z.Int("changed")
            if name == "emitter::charge":
                return z.IntVal(1)
            if name in ("analysis::bta_analyze", "emitter::emit_linked", "template::compile"):
                return z.IntVal(0), z.Int("remaining")
            return z.IntVal(0)
        raise ValueError(name)


def paths(name, start, stop, regs, mem, *domain):
    """Split all feasible branches, ending on return or first arrival at stop."""
    ident = names[name]
    code = machine.code[ident]
    terms = machine.table.functions[ident].value.fields[0].fields[1]
    if not possible(domain):
        raise ValueError(f"empty domain for {name} {start}")
    work = [(start, State(regs.copy(), mem.copy(), domain), frozenset())]
    while work:
        pc, state, visited = work.pop()
        while True:
            if visited and pc == stop:
                yield state
                break
            if pc in visited:
                raise ValueError(f"unmodeled loop {name} {pc}")
            visited = visited | {pc}
            ins = code[pc]
            pc += 1
            match ins:
                case ("Assign", dst, expr):
                    state.r[dst] = state.evaluate(expr, terms)
                case ("Store", place, value):
                    p, v = state.pointer(place), state.read(value)
                    if p.offset is None:
                        state.mem[p.name] = v
                    else:
                        state.mem[p.name] = z.Store(state.mem[p.name], p.offset, v)
                case ("allocate", dst):
                    state.r[dst] = Ptr(f"local-{dst}")
                case ("Call", dst, callee, inputs) if callee.kind == "Function":
                    symbol = machine.table.functions[callee.fields[0]].name
                    state.r[dst] = state.invoke(symbol, tuple(map(state.read, inputs)))
                case ("goto", [target]):
                    pc = target
                case ("branch", test, {1: yes} as arms, [no]) if len(arms) == 1:
                    predicate = state.read(test) == 1
                    for target, cond in ((yes, predicate), (no, z.Not(predicate))):
                        path = state.path + (z.simplify(cond),)
                        if possible(path):
                            taken = state.trace + ((pc - 1, target == yes),)
                            work.append((target, replace(state, path=path, r=state.r.copy(),
                                                         mem=state.mem.copy(), trace=taken), visited))
                    break
                case ("Return", operand):
                    state.result = state.read(operand)
                    yield state
                    break
                case _:
                    raise ValueError(ins)
