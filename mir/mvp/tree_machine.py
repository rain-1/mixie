"""Direct interpreter for the exact straight-line/branch/call MIR subset in mixie.word.

Independent of the C renderer. This is a differential test, not Rattle's
byte-addressed memory model. Trap on uninitialized reads or unsupported MIR.
"""
import operator

from frontend import need

MASK = 2**64 - 1
OPS = {("add", "wrapping"): operator.add, ("sub", "wrapping"): operator.sub,
       ("mul", "wrapping"): operator.mul, ("shr", "wrapping"): lambda a, b: a >> (b & 63),
       "bit_and": operator.and_, "lt": operator.lt, "le": operator.le,
       "ne": operator.ne, "eq": operator.eq}


def interpreter(table):
    def invoke(mem, x, y, f=0):
        locals_ = {"1": x, "2": y}

        def value(t):
            match t:
                case ("copy", i):
                    return locals_[i]
                case ("constant", ("int", "u64"), n):
                    return int(n)
                case ("operand", a):
                    return value(a)
                case ("binary", op, ("int", "u64"), a, b):
                    return OPS[op](value(a), value(b)) & MASK
                case ("load", ("further", ("deref", ("copy", "0"), ("int", "u64")), index)):
                    return mem[value(index)]
                case _:
                    raise ValueError(f"unhandled expression {t}")

        stack = [table[f]]
        while stack:
            body = stack.pop()
            while body != "skip":
                seq, stmt, body = body
                need(seq == "seq", "expected MIR statement")
                match stmt:
                    case ("assign", dst, rhs):
                        locals_[dst] = value(rhs)
                    case ("store", ("further", ("deref", ("copy", "0"), ("int", "u64")), i), a):
                        mem[value(i)] = value(a)
                    case ("cond", a, yes, no):
                        stack.append(body)
                        body = yes if value(a) else no
                    case ("call", dst, ("function", index, "[]"), [("copy", "0"), a, b]):
                        locals_[dst] = invoke(mem, value(a), value(b), int(index))
                    case ("return", a):
                        return value(a)
                    case _:
                        raise ValueError(f"unhandled statement {stmt}")
        raise ValueError("fell through a MIR function")

    return invoke
