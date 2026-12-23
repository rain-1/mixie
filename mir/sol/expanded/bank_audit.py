"""Boundary and stale-arena tests for the validated recipe bank."""

from bootstrap import Word
from frontend import need
from recipes import bank

BANK = 16384
WORDS = 65536


def audit(engine, images, plans):
    pairs = list(zip(images[::2], images[1::2], strict=True))
    arena = (Word * WORDS)(*([2**64 - 1] * WORDS))

    # Visit every record without relying on the production bank order.
    data = bank([source for source, _ in reversed(pairs)], reversed(plans))
    arena[BANK:BANK + len(data)] = data

    def refuse(size, budget, case):
        old = bytes(arena)
        cursor = engine(arena, size, budget)
        need(cursor == 0 and bytes(arena) == old, f"audit refusal failed for {case}")

    for (source, expected), plan in zip(pairs, plans, strict=True):
        arena[BANK - 1] = plan
        size = len(source)
        arena[1:1 + size] = source
        start = WORDS - len(expected)

        for budget, capacity in ((0, len(expected)), (16, 2**64 - 1)):
            arena[0] = capacity
            # A second successful call must overwrite poisoned output.
            arena[start:] = [2**64 - 1] * len(expected)
            before = bytes(arena)[:8 * start]
            cursor = engine(arena, size, budget)
            need(cursor == start and arena[start:] == expected,
                 f"audit output failed for size {size} at budget {budget}")
            need(bytes(arena)[:8 * start] == before,
                 f"audit prefix changed for size {size} at budget {budget}")

        for wrong in (0, 1, 2, 3, 4, 5, 2**64 - 1):
            if wrong != plan:
                arena[BANK - 1] = wrong
                refuse(size, 3, f"invalid schedule {wrong} for size {size}")
        arena[BANK - 1] = plan
        refuse(size - 1, 0, f"truncated source of size {size}")
        refuse(size + 1, 16, f"extended source of size {size}")
        arena[0] = 0
        refuse(size, 16, f"zero capacity for size {size}")

    arena[0] = 2**64 - 1
    refuse(0, 0, "zero source size")
    refuse(512, 16, "unmatched maximum small-module size")
    refuse(16001, 0, "source beyond maximum size")
    refuse(2**64 - 1, 16, "maximum unsigned source size")
    refuse(len(source), 2**64 - 1, "maximum unsigned budget")

    # The existing source and output are valid for the last call, while
    # zero at the head denotes a valid empty bank despite the stale records.
    arena[BANK] = 0
    refuse(len(source), 0, "empty bank with stale source, records, and output")
