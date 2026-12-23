"""Check linked decoding, dispatch and B1 transactional execution."""

from pathlib import Path
from struct import pack
import sys

from runner import Code, Span, WORDS, decode, execute

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from emitter.check import cases, linked, packet, variant
from reference import MAX_WORD, Program, evaluate


def compare(payload, remaining, dynamic, spans, steps, expected=None):
    decoded = decode(payload)
    request = decoded.request
    supplied = iter(remaining)
    bindings = dict(request.bindings)
    static = tuple(bindings[i] if i in bindings else next(supplied)
                   for i in range(len(request.program.static)))
    memory = [17] * WORDS
    baseline = memory.copy()
    want = evaluate(request.program, static, dynamic, baseline, *spans, steps=steps)
    got = execute(payload, remaining, dynamic, memory, *spans, steps=steps)
    assert got == want, (got, want)
    assert memory == baseline
    if expected is not None:
        assert got.code == expected, got


def invalid(payload):
    memory = [17] * WORDS
    try:
        decode(payload)
    except ValueError:
        pass
    else:
        raise AssertionError("accepted malformed residual")
    got = execute(payload, (), (1,), memory, Span(0, 1), Span(2, 1), steps=100)
    assert got.code == Code.INVALID and got.written == got.value == 0
    assert memory == [17] * WORDS


def main():
    spans = (Span(3, 1), Span(10, 3))
    fixtures = [payload for _, status, payload, _ in cases() if status == 0]
    for payload in fixtures:
        raw = pack(f"<{len(payload)}Q", *payload)
        assert decode(raw) == decode(payload)
        for value in (0, 1, MAX_WORD):
            for steps in (0, 3, 100):
                compare(raw, (), (value,), spans, steps)
        for end in range(len(payload)):
            invalid(payload[:end])
        invalid([*payload, 0])
        invalid(raw + b"\x00")
        invalid([3, *payload[1:]])

    self_call = fixtures[0].copy()
    call = self_call.index(11, 3 + self_call[1])
    self_call[call + 7] = 1
    invalid(self_call)
    different_bindings = fixtures[1].copy()
    call = different_bindings.index(11, 3 + different_bindings[1])
    different_bindings[call + 7] = 2
    invalid(different_bindings)

    source = Program(("program", "word"), 1, 2, (
        ("static", 1, 1), ("emit", 1), ("call", 1, 0, 0, 1), ("return", 1),
    ))
    dynamic_dispatch = linked(packet(source, [(1, 23)], 1), [
        variant(source, {0: [0, 2, 1, 23]}),
    ])
    callee = Program((), 1, 1, (("load", 0, 0), ("emit", 0), ("return", 0)))
    compare(dynamic_dispatch, (callee,), (0,), spans, 7, Code.OK)
    compare(dynamic_dispatch, (callee,), (1,), spans, 7, Code.BOUNDS)
    compare(dynamic_dispatch, (callee,), (0,), (spans[0], Span(10, 1)), 7, Code.CAPACITY)
    compare(dynamic_dispatch, (callee,), (0,), spans, 6, Code.BUDGET)
    for callee, expected in (
        (Program((), 1, 1, (("refuse",),)), Code.REFUSED),
        (Program((), 0, 1, (("return", 0),)), Code.INVALID),
        (Program((), 1, 1, (("add", 0, 0, 0), ("return", 0))), Code.OVERFLOW),
    ):
        compare(dynamic_dispatch, (callee,), (MAX_WORD,), spans, 7, expected)
    print("B3 linked residual decoder and transactional execution checks passed")


if __name__ == "__main__":
    main()
