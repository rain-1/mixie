"""Direct interpreter for the structured MIR subset used by Mixie.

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


def interpreter(table, *, counts=None):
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
            # A canonical block contains one loop. Keep its marker on the
            # stack across normal fallthrough, including from nested arms.
            if body[0] == "loop":
                stack.append(body)
                body = body[1]
            while body != "skip":
                seq, stmt, body = body
                need(seq == "seq", "expected MIR statement")
                if counts is not None:
                    counts[stmt[0]] += 1
                match stmt:
                    case ("assign", dst, rhs):
                        locals_[dst] = value(rhs)
                    case ("store", ("further", ("deref", ("copy", "0"), ("int", "u64")), i), a):
                        mem[value(i)] = value(a)
                    case ("cond", a, yes, no):
                        stack.append(body)
                        body = yes if value(a) else no
                    case ("block", ("seq", ("loop", _) as loop, "skip")):
                        stack.extend((body, loop))
                        break
                    case ("exit", "1"):
                        while stack and stack[-1][0] != "loop":
                            stack.pop()
                        need(stack, "exit outside a loop")
                        stack.pop()
                        break
                    case ("call", dst, ("function", index, "[]"), [("copy", "0"), a, b]):
                        locals_[dst] = invoke(mem, value(a), value(b), int(index))
                    case ("return", a):
                        return value(a)
                    case _:
                        raise ValueError(f"unhandled statement {stmt}")
        raise ValueError("fell through a MIR function")

    return invoke
