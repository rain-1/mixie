"""Exercise first projection through the generated S1 graph."""

from pathlib import Path
import sys

BOOTSTRAP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BOOTSTRAP / part) for part in ("selfapply", "residual")]
from generated import emit
from runner import decode, evaluate as run_residual
from reference import Code, MAX_WORD, Result, Span, WORDS, evaluate as run_b1
from interpreter import DISPATCH, DYNAMIC, INTERPRETER, Op, SLOTS, request


def client_semantics(client, accumulator, memory, read, write):
    emitted = []
    pc = 0
    while pc < SLOTS:
        op, operand = client[pc]
        pc += 1
        if op == Op.LOAD:
            if accumulator >= read.length:
                return Result(Code.BOUNDS)
            accumulator = memory[read.start + accumulator]
        elif op == Op.ADD:
            accumulator += operand
            if accumulator > MAX_WORD:
                return Result(Code.OVERFLOW)
        elif op == Op.EMIT:
            if len(emitted) >= write.length:
                return Result(Code.CAPACITY)
            emitted.append(accumulator)
        elif op == Op.SKIP_ZERO:
            pc += int(accumulator == 0)
        elif op == Op.RETURN:
            memory[write.start:write.start + len(emitted)] = emitted
            return Result(Code.OK, len(emitted), accumulator)
        elif op == Op.REFUSE:
            return Result(Code.REFUSED)
    return Result(Code.REFUSED)


def reachable(code):
    seen = set()
    pending = [0]
    while pending:
        pc = pending.pop()
        if pc in seen:
            continue
        seen.add(pc)
        op, *args = code[pc]
        if op == "branch":
            pending.extend(args[1:])
        elif op == "jump":
            pending.extend(args)
        elif op not in ("return", "refuse"):
            pending.append(pc + 1)
    return seen


def check():
    clients = (
        (((Op.LOAD, 0), (Op.SKIP_ZERO, 0), (Op.ADD, 7), (Op.EMIT, 0), (Op.RETURN, 0)),
         ((0, 1, Code.OK), (1, 1, Code.OK), (2, 1, Code.OVERFLOW),
          (3, 1, Code.BOUNDS), (0, 0, Code.CAPACITY))),
        (((Op.EMIT, 0), (Op.SKIP_ZERO, 0), (Op.REFUSE, 0), (Op.EMIT, 0), (Op.RETURN, 0)),
         ((0, 2, Code.OK), (1, 2, Code.REFUSED), (0, 1, Code.CAPACITY))),
        (((Op.ADD, 5), (Op.EMIT, 0), (Op.ADD, MAX_WORD), (Op.RETURN, 0), (Op.REFUSE, 0)),
         ((0, 1, Code.OVERFLOW), (MAX_WORD, 1, Code.OVERFLOW))),
    )
    for index, (client, cases) in enumerate(clients, 1):
        specialization = request(client)
        status, words = emit(specialization)
        assert status == 0, (index, status)
        residual = decode(words)
        assert residual.request == specialization and not residual.static
        code = residual.variants[0].program.code
        live = reachable(code)
        reached_dispatch = DISPATCH & live
        dead_dispatch = DISPATCH - live
        assert reached_dispatch and dead_dispatch
        assert all(code[pc][0] == "jump" for pc in reached_dispatch)
        assert all(code[pc][0] == "branch" for pc in dead_dispatch)
        live_dynamic = DYNAMIC & live
        assert bool(live_dynamic) == (index in (1, 2))
        assert all(code[pc] == INTERPRETER.code[pc] for pc in live_dynamic)
        for value, capacity, outcome in cases:
            initial = [97] * WORDS
            initial[10:13] = [0, 11, MAX_WORD]
            expected, source, actual = initial.copy(), initial.copy(), initial.copy()
            read, write = Span(10, 3), Span(20, capacity)
            reference = client_semantics(client, value, expected, read, write)
            bindings = tuple(arg for _, arg in specialization.bindings)
            assert reference.code == outcome
            assert run_b1(INTERPRETER, bindings, (value,), source, read, write, steps=1000) == reference
            assert run_residual(residual, (), (value,), actual, read, write, steps=1000) == reference
            assert source == actual == expected
        print(f"client {index}: {len(reached_dispatch)} dispatch branches replaced, "
              f"{len(dead_dispatch)} dispatch branches unreachable, "
              f"{len(live_dynamic)} dynamic branches retained, {len(cases)} cases passed")


if __name__ == "__main__":
    check()
