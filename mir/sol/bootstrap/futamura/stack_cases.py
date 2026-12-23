"""Held-out stack programs and their independent execution oracle."""

from pathlib import Path
import sys

BOOTSTRAP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BOOTSTRAP / part) for part in ("semantics", "stackvm")]
from reference import MAX_WORD, Span, WORDS
from vm import Op, oracle


def cases():
    clients = (
        # After emitting the first input, branch on the second and optionally load.
        (((Op.EMIT, 0), (Op.SKIP_ZERO, 0), (Op.LOAD, 0),
          (Op.EMIT, 0), (Op.RETURN, 0), (Op.REFUSE, 0)),
         (((19, 0), 2), ((19, 1), 2), ((19, 2), 2), ((19, 3), 2),
          ((19, 1), 1), ((19, 0), 0))),
        # Adding a large constant can overflow after the first emission.
        (((Op.EMIT, 0), (Op.SKIP_ZERO, 0), (Op.PUSH, MAX_WORD - 1),
          (Op.ADD, 0), (Op.RETURN, 0), (Op.REFUSE, 0)),
         (((42, 0), 1), ((42, 1), 1), ((42, 2), 1), ((MAX_WORD, 0), 1))),
        # The zero path skips refusal and reaches the sixth instruction.
        (((Op.PUSH, 23), (Op.EMIT, 0), (Op.SKIP_ZERO, 0),
          (Op.REFUSE, 0), (Op.EMIT, 0), (Op.RETURN, 0)),
         (((0, 7), 2), ((1, 7), 2), ((0, 7), 1))),
    )
    read = Span(600, 3)
    for client, samples in clients:
        for dynamic, capacity in samples:
            program = [word for op, arg in client for word in (int(op), arg)]
            initial = [97] * WORDS
            initial[read.start:read.start + read.length] = [0, 37, MAX_WORD]
            write = Span(WORDS - 2, capacity)
            final = initial.copy()
            result = oracle(program, dynamic, final, read, write)
            yield program, dynamic, initial, read, write, (result, final)
