"""Transactional word-arena boundary for bootstrap entry points."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "semantics"))
from reference import Code, MAX_WORD, Result, Span, WORDS, word


class _Abort(Exception):
    pass


def checked_add(left, right):
    """Add two ABI words with the reference evaluator's overflow rule."""
    if not word(left) or not word(right):
        raise _Abort(Code.INVALID)
    if right > MAX_WORD - left:
        raise _Abort(Code.OVERFLOW)
    return left + right


class _Transaction:
    def __init__(self, source, capacity):
        self._source = source
        self._capacity = capacity
        self._pending = []

    @property
    def input_length(self):
        return len(self._source)

    def load(self, index):
        if not word(index) or index >= self.input_length:
            raise _Abort(Code.BOUNDS)
        return self._source[index]

    def emit(self, value):
        if not word(value):
            raise _Abort(Code.INVALID)
        if len(self._pending) == self._capacity:
            raise _Abort(Code.CAPACITY)
        self._pending.append(value)

    def refuse(self):
        raise _Abort(Code.REFUSED)

    def exhaust_budget(self):
        raise _Abort(Code.BUDGET)


def run(memory, read_span, write_span, body):
    """Run a trusted entry with a read-only input view and staged output."""
    if not (
        type(memory) is list and len(memory) == WORDS and all(map(word, memory))
        and isinstance(read_span, Span) and read_span.valid()
        and isinstance(write_span, Span) and write_span.valid()
    ):
        return Result(Code.INVALID)
    read_end = read_span.start + read_span.length
    write_end = write_span.start + write_span.length
    if (read_span.length and write_span.length
            and read_span.start < write_end and write_span.start < read_end):
        return Result(Code.INVALID)
    transaction = _Transaction(tuple(memory[read_span.start:read_end]), write_span.length)
    try:
        value = body(transaction)
    except _Abort as failure:
        return Result(failure.args[0])
    if not word(value):
        return Result(Code.INVALID)
    written = len(transaction._pending)
    first = write_span.start
    memory[first:first + written] = transaction._pending
    return Result(Code.OK, written, value)
