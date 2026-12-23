"""Finite instruction templates for the two DP schedules in postfix Words."""
from frontend import need

# Template fields below 256 are literal. The row loop adjusts register and
# column numbers, and the scan reads scalar fragments from the actual input.
UP, DOWN, INPUT, CAPTURE = 256, 512, 1024, 2048


def block(tokens, repeat=1):
    return [repeat, len(tokens), *tokens]


def move(dst, operand):
    return [8, dst + 8, *operand, 8, 8, 7, 8, 3]


def array(source):
    # The canonical recursive suffix shape has one call to slot 0 into
    # local 12. Its postfix continuation is the many-element score tree.
    split, = [i for i in range(len(source)) if source[i:i+4] == [18, 20, 18, 6]]
    many = range(12, split)
    one = range(split + 61, len(source) - 26)
    need(source[one.start] == source[many.start] == 0, "missing score continuation")
    seed = [INPUT + p for p in (4, 5, 6)]
    tokens = [
        0, 19, 9, 17, 6, 8, 8, 7, 8, 3,  # return next
        0, 10, 10, 10, 6, 8, 9, 7, 8, 3,  # decrement count
        *move(7, [8, 9, 7]), *move(6, [13, 6]),
        *move(9, [24, 6]), *move(12, [17, 6]),  # rotate
        *(CAPTURE + i + 1 for i in many), *(CAPTURE + i + 1 for i in one),
        22, 15, 6, 8, 8, 7, 1,  # singleton test
        16, 13, 9, 6, 8, 8, 7, 9, 3, 10, 9, 9, 6, 8, 9, 7, 8, 3,
        23, 10, 6, 8, 8, 7, 4,  # while count != 0
        *move(7, [8, 8, 7]), *move(6, [8, 8, 7]),
        *move(12, seed), *move(9, seed), 9, 9, 9, 6, 10, 6, 8, 3, 20, 5,
    ]
    return block(tokens)


def grid(diagonal):
    # Reverse postfix order. Emit the body for columns 39 down to 0,
    # then the 40 initializers for registers 10 through 49.
    cell = [
        *move(6, [15, 6]), *move(DOWN + 49, [13, 6]),
        9, 13, 16, 6, *([14, 6] if diagonal else [8, 8, 7]), 8, 3,
        9, 16, 15, 6, 13, 6, 8, 3, *move(7, [DOWN + 57, 6]),
        20, 8, DOWN + 47, 7, 10, 6, 1,
    ]
    one = [8, 9, 7]
    return [
        *block([0, 19, 9, 13, 6, 8, 8, 7, 8, 3] + [0] * 81),
        *block(cell, 40),
        *block([*move(6, one), *move(5, one), 10, 9, 9, 6, 8, 9, 7, 8, 3,
                23, 9, 6, 8, 8, 7, 4, *move(5, one)]),
        *block(move(UP + 10, one), 40), *block([53, 5]),
    ]


def bank(sources, plans):
    data = []
    sizes = set()
    for source, plan in zip(sources, plans, strict=True):
        n = len(source)
        need(n not in sizes and 0 < n <= 512, "ambiguous source length")
        sizes.add(n)
        need(plan in (1, 2, 3), "unrecognized dependency schedule")
        recipe = array(source) if plan == 1 else grid(plan == 3)
        i = length = 0
        while i < len(recipe):
            repeat, width = recipe[i:i+2]
            length += repeat * width
            i += 2 + width
        need(i == len(recipe) and 0 < length <= 32768, "invalid expansion")
        data.extend([n, length, plan, len(recipe), *source, *recipe])
    need(len(data) < 16384, "bank too large")
    return [*data, 0]
