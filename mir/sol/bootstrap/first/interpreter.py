"""Fixed B1 interpreter for five accumulator-machine instructions."""

from enum import IntEnum

from reference import Code, MAX_WORD, Program, Result, SpecializationRequest, word


class Op(IntEnum):
    LOAD = 0
    ADD = 1
    EMIT = 2
    SKIP_ZERO = 3
    RETURN = 4
    REFUSE = 5


SLOTS = 5
ACC, OPCODE, OPERAND, TAG, MATCH = range(5)


def _interpreter():
    code = []
    labels = {}
    dispatch = set()
    dynamic = set()

    def mark(label):
        labels[label] = len(code)

    for slot in range(SLOTS):
        mark((slot, "enter"))
        next_slot = (slot + 1, "enter")
        code.extend((("static", OPCODE, 2 * slot), ("static", OPERAND, 2 * slot + 1)))
        for op in Op:
            mark((slot, op))
            code.extend((("const", TAG, int(op)), ("eq", MATCH, OPCODE, TAG)))
            dispatch.add(len(code))
            failure = (slot, Op(op + 1)) if op != Op.REFUSE else (SLOTS, "enter")
            code.append(("branch", MATCH, (slot, op, "body"), failure))
        for op, operation in (
            (Op.LOAD, ("load", ACC, ACC)),
            (Op.ADD, ("add", ACC, ACC, OPERAND)),
            (Op.EMIT, ("emit", ACC)),
        ):
            mark((slot, op, "body"))
            code.extend((operation, ("jump", next_slot)))
        mark((slot, Op.SKIP_ZERO, "body"))
        dynamic.add(len(code))
        code.append(("branch", ACC, next_slot, (min(slot + 2, SLOTS), "enter")))
        mark((slot, Op.RETURN, "body"))
        code.append(("return", ACC))
        mark((slot, Op.REFUSE, "body"))
        code.append(("refuse",))
    mark((SLOTS, "enter"))
    code.append(("refuse",))
    resolved = tuple(tuple(labels[arg] if isinstance(arg, tuple) else arg for arg in insn)
                     for insn in code)
    return Program(("word",) * (2 * SLOTS), 1, 5, resolved), dispatch, dynamic


INTERPRETER, DISPATCH, DYNAMIC = _interpreter()


def request(client):
    if (len(client) != SLOTS
            or any(not isinstance(op, Op) or not word(arg) for op, arg in client)):
        raise ValueError("expected five opcode and word pairs")
    bindings = tuple(enumerate(value for op, arg in client for value in (int(op), arg)))
    return SpecializationRequest(INTERPRETER, bindings, 100000, 1)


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
