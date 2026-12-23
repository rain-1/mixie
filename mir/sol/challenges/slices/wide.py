"""Generate arena MIR for the Frog Energy rolling scan.

The ABI passes the arena pointer, start, and length. The input range must
end at or before word 65535. The routine returns the low half and writes the
high half to word 65535.
"""

from pathlib import Path
import sys

import backend

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from generate import WORD, binary, constant, copy, move, sequence

HIGH_WORD = 65535
ADD = ("add", "wrapping")
SUB = ("sub", "wrapping")

START = 1
LENGTH = 2
FLAG = 3
ADDRESS = 4
END = 5
HEIGHT = 6
NEIGHBOR = 7
SKIP_HEIGHT = 8
NEXT_LOW = 9
NEXT_HIGH = 10
AFTER_LOW = 11
AFTER_HIGH = 12
ONE_LOW = 13
ONE_HIGH = 14
TWO_LOW = 15
TWO_HIGH = 16
PENULTIMATE = 17


PLACE = ("further", ("deref", copy(0), WORD), copy(ADDRESS))


def arena_index(index):
    return binary(ADDRESS, "bit_and", index, constant(HIGH_WORD))


def fetch(slot, index):
    return arena_index(index), ("assign", str(slot), ("load", PLACE))


def branch(op, left, right, yes, no="skip"):
    return (
        binary(FLAG, op, left, right),
        ("cond", copy(FLAG), yes, no),
    )


def candidate(low, high, tail_low, tail_high, neighbor):
    """Add the u64 distance to a two-word tail with an explicit carry."""
    return (
        *branch(
            "lt", copy(HEIGHT), copy(neighbor),
            sequence(binary(low, SUB, copy(neighbor), copy(HEIGHT))),
            sequence(binary(low, SUB, copy(HEIGHT), copy(neighbor))),
        ),
        binary(low, ADD, copy(low), copy(tail_low)),
        move(high, copy(tail_high)),
        *branch(
            "lt", copy(low), copy(tail_low),
            sequence(binary(high, ADD, copy(high), constant(1))),
        ),
    )


def generate_body():
    """Return the number of word locals and the scan body."""
    choose_two = sequence(move(ONE_LOW, copy(TWO_LOW)), move(ONE_HIGH, copy(TWO_HIGH)))
    compare = branch(
        "lt", copy(TWO_HIGH), copy(ONE_HIGH), choose_two,
        sequence(*branch(
            "eq", copy(TWO_HIGH), copy(ONE_HIGH),
            sequence(*branch("lt", copy(TWO_LOW), copy(ONE_LOW), choose_two)),
        )),
    )
    # At each step, the two tails cache the costs at the next two stones.
    scan = sequence(
        binary(END, SUB, copy(END), constant(1)),
        binary(LENGTH, SUB, copy(LENGTH), constant(1)),
        *fetch(HEIGHT, copy(END)),
        *candidate(ONE_LOW, ONE_HIGH, NEXT_LOW, NEXT_HIGH, NEIGHBOR),
        *branch(
            "ne", copy(END), copy(PENULTIMATE),
            sequence(
                *candidate(TWO_LOW, TWO_HIGH, AFTER_LOW, AFTER_HIGH, SKIP_HEIGHT),
                *compare,
            ),
        ),
        move(SKIP_HEIGHT, copy(NEIGHBOR)),
        move(NEIGHBOR, copy(HEIGHT)),
        move(AFTER_LOW, copy(NEXT_LOW)),
        move(AFTER_HIGH, copy(NEXT_HIGH)),
        move(NEXT_LOW, copy(ONE_LOW)),
        move(NEXT_HIGH, copy(ONE_HIGH)),
    )
    scan_loop = sequence(*branch(
        "ne", copy(LENGTH), constant(0), scan, sequence(("exit", "1")),
    ))
    body = sequence(
        move(NEXT_LOW, constant(0)),
        move(NEXT_HIGH, constant(0)),
        *branch(
            "ne", copy(LENGTH), constant(0),
            sequence(
                binary(LENGTH, SUB, copy(LENGTH), constant(1)),
                binary(END, ADD, copy(START), copy(LENGTH)),
                *fetch(NEIGHBOR, copy(END)),
                binary(PENULTIMATE, SUB, copy(END), constant(1)),
                move(SKIP_HEIGHT, constant(0)),
                move(AFTER_LOW, constant(0)),
                move(AFTER_HIGH, constant(0)),
                ("block", sequence(("loop", scan_loop))),
            ),
        ),
        arena_index(constant(HIGH_WORD)),
        ("store", PLACE, copy(NEXT_HIGH)),
        ("return", copy(NEXT_LOW)),
    )
    return PENULTIMATE - 4, body


def generate():
    """Return the arena expression for the scan."""
    slots, body = generate_body()
    return f"[ make {slots} {backend.term(body)} ]\n"
