"""Recognize pure scalar recurrences in lowered Mixie statements."""

WORD = ("int", "u64")
PARAMETER = ("copy", "1")
U64_LIMIT = 1 << 64


def word(operand):
    match operand:
        case ("constant", ("int", "u64"), str(value)) if (
            value.isascii() and value.isdecimal() and len(value) <= 20
        ):
            number = int(value)
            if number < U64_LIMIT:
                return number
    return None


def local(name):
    return (
        isinstance(name, str)
        and name.isascii()
        and name.isdecimal()
        and name[0] != "0"
        and name not in {"1", "2", "3", "4"}
    )


def recognize(statements):
    """Return base values in parameter order for a sum over shifts 1 through k."""
    seeds = {}
    split = 0
    while split + 1 < len(statements):
        match statements[split:split + 2]:
            case [
                ("assign", "3", ("binary", "eq", ("int", "u64"), left, right)),
                ("cond", ("copy", "3"), ("seq", ("return", value), "skip"), "skip"),
            ]:
                if right == PARAMETER:
                    left, right = right, left
                index, seed = word(right), word(value)
                if left != PARAMETER or index is None or seed is None or index in seeds:
                    return None
                seeds[index] = seed
                split += 2
            case _:
                break

    width = len(seeds)
    if width not in (2, 3) or seeds.keys() != set(range(width)) or split >= len(statements):
        return None

    # Each definition must be consumed exactly once. This rules out unused
    # computations and ensures that the returned sum contains each call once.
    defined = set()
    shifts = {}
    sums = set()
    offsets = set()
    for stmt in statements[split:-1]:
        match stmt:
            case (
                "assign", dst,
                ("binary", ("sub", "wrapping"), ("int", "u64"), ("copy", "1"), amount),
            ):
                offset = word(amount)
                if offset is None or not 1 <= offset <= width:
                    return None
                shifts[dst] = offset
            case (
                "call", dst, ("function", "0", "[]"),
                [("copy", "0"), ("copy", src), ("constant", ("int", "u64"), "0")],
            ) if src in shifts:
                offset = shifts.pop(src)
                if offset in offsets:
                    return None
                offsets.add(offset)
                sums.add(dst)
            case (
                "assign", dst,
                ("binary", ("add", "wrapping"), ("int", "u64"), ("copy", left), ("copy", right)),
            ) if left != right and left in sums and right in sums:
                sums.difference_update((left, right))
                sums.add(dst)
            case _:
                return None
        if not local(dst) or dst in defined:
            return None
        defined.add(dst)

    match statements[-1]:
        case ("return", ("copy", result)) if (
            sums == {result} and not shifts and len(offsets) == width
        ):
            return tuple(seeds[index] for index in range(width))
    return None
