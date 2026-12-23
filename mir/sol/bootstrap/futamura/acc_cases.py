"""Held-out accumulator programs and their independent execution oracle."""

from pathlib import Path
import sys

BOOTSTRAP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BOOTSTRAP / part) for part in ("semantics", "first")]
from interpreter import Op, client_semantics
from reference import MAX_WORD, Span, WORDS


def cases():
    clients = (
        # A nonzero input loads after staging the first emission.
        ((Op.EMIT, 0), (Op.SKIP_ZERO, 0), (Op.LOAD, 0),
         (Op.EMIT, 0), (Op.RETURN, 0)),
        # Zero skips addition. Overflow or a later bounds failure rolls back emission.
        ((Op.EMIT, 0), (Op.SKIP_ZERO, 0), (Op.ADD, 1),
         (Op.LOAD, 0), (Op.RETURN, 0)),
        # A loaded zero skips return and refuses after staging an emission.
        ((Op.LOAD, 0), (Op.EMIT, 0), (Op.SKIP_ZERO, 0),
         (Op.RETURN, 0), (Op.REFUSE, 0)),
    )
    inputs = (
        (Span(600, 3), 603, ((0, 2), (1, 2), (2, 2), (3, 2), (1, 1))),
        (Span(600, 3), WORDS - 1, ((0, 1), (1, 1), (2, 1), (MAX_WORD, 1), (2, 0))),
        (Span(600, 3), 700, ((0, 1), (1, 1), (2, 1), (3, 1), (1, 0))),
    )
    for client, (read, write_start, samples) in zip(clients, inputs):
        for value, capacity in samples:
            program = [word for op, arg in client for word in (int(op), arg)]
            initial = [97] * WORDS
            initial[read.start:read.start + read.length] = [0, 37, MAX_WORD]
            write = Span(write_start, capacity)
            final = initial.copy()
            result = client_semantics(client, value, final, read, write)
            yield program, (value,), initial, read, write, (result, final)
