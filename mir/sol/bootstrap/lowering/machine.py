"""Lower structured production MIR into a small register machine for differential tests."""
from dataclasses import dataclass
import operator


class Unsupported(ValueError):
    pass


@dataclass(frozen=True)
class Product:
    tag: int
    fields: tuple


@dataclass
class Cell:
    value: object = None
    readonly: bool = False


@dataclass(frozen=True)
class Pointer:
    cell: Cell
    index: int | None = None

    def offset(self, amount):
        index = (self.index or 0) + amount
        if not isinstance(self.cell.value, (tuple, list)) or not 0 <= index <= len(self.cell.value):
            raise Unsupported("pointer outside allocation")
        return Pointer(self.cell, index)

    def get(self):
        value = self.cell.value
        if value is None:
            raise Unsupported("uninitialized storage")
        if self.index is None:
            return tuple(value) if isinstance(value, list) else value
        if self.index >= len(value):
            raise Unsupported("one-past load")
        return value[self.index]

    def put(self, value):
        if self.cell.readonly:
            raise Unsupported("write to static")
        if self.index is None:
            self.cell.value = value
        else:
            self.get()
            array = self.cell.value
            # Materialize a private mutable backing on first write. Whole-value
            # loads still return immutable snapshots, even across aliases.
            if isinstance(array, tuple):
                array = self.cell.value = list(array)
            array[self.index] = value


@dataclass(frozen=True)
class Field:
    base: object
    tag: int
    index: int

    def get(self):
        obj = self.base.get()
        if obj.tag != self.tag:
            raise Unsupported("inactive field")
        return obj.fields[self.index]

    def put(self, value):
        obj = self.base.get()
        if obj.tag != self.tag:
            raise Unsupported("inactive field")
        fields = list(obj.fields)
        fields[self.index] = value
        self.base.put(Product(obj.tag, tuple(fields)))


def slice_arg(words, readonly=True):
    return Product(0, (Pointer(Cell(tuple(words), readonly)), len(words)))


def lower(body):
    """Resolve block exits and loop back edges into absolute branch destinations."""
    code = []

    def emit(seq, exits):
        for node in seq:
            kind, fields = node.kind, node.fields
            if kind in ("Block", "Loop"):
                start = len(code)
                dest = [start]
                emit(fields[0], [dest] + exits)
                if kind == "Loop":
                    code.append(("goto", dest))
                else:
                    dest[0] = len(code)
            elif kind == "Exit":
                code.append(("goto", exits[fields[0]]))
            elif kind in ("Switch", "Cond"):
                arms = ([(a.fields[0], a.fields[1]) for a in fields[1]]
                        if kind == "Switch" else [((1,), fields[1])])
                cases, end, default = {}, [], []
                code.append(("branch", fields[0], cases, default))
                for keys, arm in arms:
                    cases.update(dict.fromkeys(keys, len(code)))
                    emit(arm, exits)
                    code.append(("goto", end))
                default.append(len(code))
                emit(fields[2], exits)
                end.append(len(code))
            elif kind == "WithStorage":
                code.append(("allocate", fields[0]))
                emit(fields[2], exits)
            elif kind in ("Assign", "Store", "Call", "Return", "Unreachable"):
                code.append((kind, *fields))
            else:
                raise Unsupported(kind)
    emit(body, [])
    return code


def width(ty):
    if ty.kind == "Usize":
        return 64
    if ty.kind == "Bool":
        return 1
    if ty.kind == "Int" and ty.fields[0].kind.startswith("U"):
        return int(ty.fields[0].kind[1:])
    raise Unsupported(ty.kind)


def term(terms, ty):
    return terms[ty.fields[0]] if ty.kind == "Term" else ty


def aggregate(terms, ty, tag, fields):
    layout = term(terms, ty)
    if layout.kind == "Array":
        size = terms[layout.fields[1]].fields[0]
        if len(fields) != size or tag:
            raise Unsupported("array shape")
        return fields
    return Product(tag, fields)


def static(terms, value):
    match value.kind, value.fields:
        case "Scalar", (_, n):
            return n
        case "Aggregate", (ty, tag, fields):
            return aggregate(terms, ty, tag, tuple(static(terms, x) for x in fields))
        case "Repeat", (_, n, item):
            return (static(terms, item),) * n
    raise Unsupported(value.kind)


OPS = {"Add": operator.add, "Sub": operator.sub, "Mul": operator.mul,
       "Div": operator.floordiv, "Rem": operator.mod, "Eq": operator.eq,
       "Ne": operator.ne, "Lt": operator.lt, "Le": operator.le, "Gt": operator.gt,
       "Ge": operator.ge, "BitAnd": operator.and_, "BitOr": operator.or_, "BitXor": operator.xor}


class Machine:
    def __init__(self, linked):
        self.table = linked
        self.code = {}
        self.statics = {}
        for ident, f in linked.functions.items():
            if f.value.fields[4].kind != "Start":
                raise Unsupported("resumable entry")
            self.code[ident] = lower(f.value.fields[5])
        for ident, decl in linked.declarations.items():
            if decl.value.kind == "Static":
                _, terms, _, value, mutable = decl.value.fields[0].fields
                if mutable:
                    raise Unsupported("mutable static")
                self.statics[ident] = Pointer(Cell(static(terms, value), True))

    def run(self, *args, limit=2000000):
        self.remaining = limit
        return self.call(self.table.entry, args, ())

    def call(self, ident, args, params):
        generics, inputs, _, locals_, _, _ = self.table.functions[ident].value.fields
        n, own = generics.fields
        if len(inputs) != len(args) or n != len(params):
            raise Unsupported("arity")
        terms = params + own
        regs = list(args) + [None] * len(locals_)

        def read(x):
            if x.kind == "Copy":
                v = regs[x.fields[0]]
                if v is None:
                    raise Unsupported("uninitialized register")
                return v
            if x.kind in ("Constant", "WideConstant"):
                return x.fields[1]
            raise Unsupported(x.kind)

        def place(p):
            base, _, projections = p.fields
            ptr = read(base)
            for proj in projections:
                if proj.kind == "Field":
                    ptr = Field(ptr, *proj.fields)
                    continue
                if proj.kind not in ("Element", "Further"):
                    raise Unsupported(proj.kind)
                ptr = ptr.offset(read(proj.fields[0]))
            return ptr

        def evaluate(x):
            match x.kind, x.fields:
                case "Operand", (a,):
                    return read(a)
                case "Construct", (ty, tag, items):
                    return aggregate(terms, ty, tag, tuple(map(read, items)))
                case "Extract", (a, tag, field):
                    obj = read(a)
                    if obj.tag != tag:
                        raise Unsupported("inactive field")
                    return obj.fields[field]
                case "VariantAt", (p,):
                    return place(p).get().tag
                case "VariantOf", (a,):
                    return read(a).tag
                case "AddressOf", (p,):
                    return place(p)
                case "Load", (p,):
                    return place(p).get()
                case "StaticPointer", (i,):
                    return self.statics[i]
                case "ConstValue", (i,) if terms[i].kind == "Const":
                    return terms[i].fields[0]
                case "Unary", (op, ty, a) if op.kind == "Not":
                    return read(a) ^ ((1 << width(ty)) - 1)
                case "Binary", (op, ty, a, b) if op.kind in OPS:
                    result = int(OPS[op.kind](read(a), read(b)))
                    if op.kind in ("Eq", "Ne"):
                        return result
                    if ty.kind == "Int" and ty.fields[0].kind == "I32":
                        if op.kind not in ("Add", "Sub") or not 0 <= result < (1 << 31):
                            raise Unsupported("signed counter range")
                        return result
                    bound = 1 << width(ty)
                    if op.fields and op.fields[0].kind == "Wrapping":
                        return result % bound
                    if op.fields and op.fields[0].kind != "Strict":
                        raise Unsupported(op.kind)
                    if not 0 <= result < bound:
                        raise Unsupported("strict arithmetic overflow")
                    return result
                case "Cast", (src, dst, a):
                    width(src)
                    if 0 <= read(a) < 1 << width(dst):
                        return read(a)
                case ("SizeOf" | "AlignOf"), (ty,):
                    resolved = term(terms, ty)
                    if resolved.kind == "Array" and x.kind == "AlignOf":
                        return 8
                    return width(resolved.fields[0] if resolved.kind == "Type" else resolved) // 8
                case "Intrinsic", (intr, operands):
                    values = tuple(map(read, operands))
                    if intr.kind == "Repeat":
                        array = term(terms, intr.fields[0])
                        return (values[0],) * terms[array.fields[1]].fields[0]
                    # The range helper offsets a u64 pointer within one allocation.
                    if intr.kind == "Addr":
                        return (values[0].index or 0) * 8
                    if intr.kind == "WithAddr" and values[1] % 8 == 0:
                        if values[0] == 0:
                            return Pointer(Cell((), True))
                        return Pointer(values[0].cell).offset(values[1] // 8)
            raise Unsupported(x.kind)

        pc = 0
        code = self.code[ident]
        while self.remaining > 0:
            self.remaining -= 1
            instr = code[pc]
            pc += 1
            match instr:
                case "allocate", i:
                    regs[i] = Pointer(Cell())
                case "Assign", i, expr:
                    regs[i] = evaluate(expr)
                case "Store", p, value:
                    place(p).put(read(value))
                case "goto", target:
                    pc = target[0]
                case "branch", test, cases, default:
                    pc = cases.get(read(test), default[0])
                case "Call", i, callee, inputs if callee.kind == "Function":
                    target, substitutions = callee.fields
                    if any(s.kind != "Known" for s in substitutions):
                        raise Unsupported("dynamic generic")
                    actual = tuple(terms[s.fields[0]] for s in substitutions)
                    regs[i] = self.call(target, tuple(map(read, inputs)), actual)
                case "Return", operand:
                    return read(operand)
                case _:
                    raise Unsupported(instr[0])
        raise Unsupported("execution limit")
