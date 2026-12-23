"""Generate read-only arena MIR for the Spaced Donations suffix scan.

The ABI passes the arena pointer, start, and length. The input range must
fit in the 65536-word arena and each candidate take sum must fit in a word.
"""

from pathlib import Path
import sys

import backend

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from generate import WORD, binary, constant, copy, move, sequence

START = 1
LENGTH = 2
FLAG = 3
INDEX = 4
END = 5
NEXT = 6
AFTER = 7
THIRD = 8
TAKE = 9


def generate_body():
    """Return the number of word locals and the scan body."""
    sub = ("sub", "wrapping")
    add = ("add", "wrapping")
    place = ("further", ("deref", copy(0), WORD), copy(INDEX))
    scan = sequence(
        binary(LENGTH, sub, copy(LENGTH), constant(1)),
        binary(END, sub, copy(END), constant(1)),
        binary(INDEX, "bit_and", copy(END), constant(65535)),
        ("assign", str(TAKE), ("load", place)),
        binary(TAKE, add, copy(TAKE), copy(THIRD)),
        binary(FLAG, "lt", copy(TAKE), copy(NEXT)),
        ("cond", copy(FLAG), sequence(move(TAKE, copy(NEXT))), "skip"),
        move(THIRD, copy(AFTER)),
        move(AFTER, copy(NEXT)),
        move(NEXT, copy(TAKE)),
    )
    body = sequence(
        binary(END, add, copy(START), copy(LENGTH)),
        *(move(slot, constant(0)) for slot in (NEXT, AFTER, THIRD)),
        ("block", sequence(("loop", sequence(
            binary(FLAG, "ne", copy(LENGTH), constant(0)),
            ("cond", copy(FLAG), scan, sequence(("exit", "1"))),
        )))),
        ("return", copy(NEXT)),
    )
    return TAKE - 4, body


def generate():
    """Return the arena expression for the scan."""
    slots, body = generate_body()
    return f"[ make {slots} {backend.term(body)} ]\n"
