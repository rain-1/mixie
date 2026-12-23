"""Generate direct arena MIR for a recognized rolling sum recurrence."""

import backend

WORD = ("int", "u64")


def sequence(*statements):
    body = "skip"
    for statement in reversed(statements):
        body = ("seq", statement, body)
    return body


def copy(slot):
    return ("copy", str(slot))


def constant(value):
    return ("constant", WORD, str(value))


def move(slot, value):
    return ("assign", str(slot), ("operand", value))


def binary(slot, op, left, right):
    return ("assign", str(slot), ("binary", op, WORD, left, right))


def generate_body(seeds: tuple[int, ...]):
    """Return the number of word locals and the corresponding direct body."""
    if len(seeds) not in (2, 3) or any(
        type(seed) is not int or not 0 <= seed < 2**64 for seed in seeds
    ):
        raise ValueError("expected two or three u64 seeds")

    # Before each update, these slots hold consecutive values, oldest first.
    slots = list(range(5, 5 + len(seeds)))
    total = slots[-1] + 1
    guards = []
    for index, seed in enumerate(seeds[:-1]):
        guards.extend([
            binary(3, "eq", copy(1), constant(index)),
            ("cond", copy(3), sequence(("return", constant(seed))), "skip"),
        ])

    # Accumulate from oldest to newest so all old values remain available.
    add = ("add", "wrapping")
    update = [binary(total, add, copy(slots[0]), copy(slots[1]))]
    for slot in slots[2:]:
        update.append(binary(total, add, copy(total), copy(slot)))
    update.extend(move(dst, copy(src)) for dst, src in zip(slots, slots[1:]))
    update.append(move(slots[-1], copy(total)))
    subtract = ("sub", "wrapping")
    loop = sequence(
        binary(3, "ne", copy(1), constant(0)),
        ("cond", copy(3),
         sequence(*update, binary(1, subtract, copy(1), constant(1))),
         sequence(("exit", "1"))),
    )
    body = sequence(
        *guards,
        *(move(slot, constant(seed)) for slot, seed in zip(slots, seeds, strict=True)),
        binary(1, subtract, copy(1), constant(len(seeds) - 1)),
        ("block", sequence(("loop", loop))),
        ("return", copy(slots[-1])),
    )
    return len(slots) + 1, body


def generate(seeds: tuple[int, ...]) -> str:
    """Return a single-function arena expression for the rolling recurrence."""
    slots, body = generate_body(seeds)
    return f"[ make {slots} {backend.term(body)} ]\n"
