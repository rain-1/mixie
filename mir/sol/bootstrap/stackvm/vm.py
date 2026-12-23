"""A bounded two-word stack machine in the version 1 bootstrap instruction set."""

from enum import IntEnum

from reference import Code, MAX_WORD, Program, Result, Span, WORDS, word


class Op(IntEnum):
    PUSH = 0
    ADD = 1
    LOAD = 2
    EMIT = 3
    SKIP_ZERO = 4
    RETURN = 5
    REFUSE = 6


SLOTS = 6
TOP, SECOND, ZERO, OPCODE, TAG, MATCH = range(6)


def _interpreter():
    code = [("const", ZERO, 0)]
    labels = {}

    def mark(label):
        labels[label] = len(code)

    for slot in range(SLOTS):
        mark((slot, Op.PUSH))
        code.append(("static", OPCODE, 2 * slot))
        next_slot = (slot + 1, Op.PUSH)
        for op in list(Op)[:-1]:
            if op != Op.PUSH:
                mark((slot, op))
            code.extend((
                ("const", TAG, int(op)),
                ("eq", MATCH, OPCODE, TAG),
                ("branch", MATCH, (slot, op, "body"),
                 (slot, Op(op + 1)) if op != Op.RETURN else (SLOTS, Op.PUSH)),
            ))

        mark((slot, Op.PUSH, "body"))
        code.extend((
            ("add", SECOND, TOP, ZERO),
            ("static", TOP, 2 * slot + 1),
            ("jump", next_slot),
        ))
        mark((slot, Op.ADD, "body"))
        code.extend((
            ("add", TOP, TOP, SECOND),
            ("const", SECOND, 0),
            ("jump", next_slot),
        ))
        mark((slot, Op.LOAD, "body"))
        code.extend((("load", TOP, TOP), ("jump", next_slot)))
        mark((slot, Op.EMIT, "body"))
        code.extend((
            ("emit", TOP),
            ("add", TOP, SECOND, ZERO),
            ("const", SECOND, 0),
            ("jump", next_slot),
        ))
        mark((slot, Op.SKIP_ZERO, "body"))
        code.append(("branch", TOP, next_slot, (min(slot + 2, SLOTS), Op.PUSH)))
        mark((slot, Op.RETURN, "body"))
        code.append(("return", TOP))

    mark((SLOTS, Op.PUSH))
    code.append(("refuse",))
    resolved = tuple(tuple(labels.get(arg, arg) for arg in insn) for insn in code)
    return Program(("word",) * (2 * SLOTS), 2, 6, resolved)


INTERPRETER = _interpreter()


def oracle(program, dynamic, memory, read, write):
    """Execute the flat client directly, committing output only on return."""
    if not (
        len(program) == 2 * SLOTS and all(map(word, program))
        and len(dynamic) == 2 and all(map(word, dynamic))
        and isinstance(memory, list) and len(memory) == WORDS and all(map(word, memory))
        and isinstance(read, Span) and read.valid()
        and isinstance(write, Span) and write.valid()
    ):
        return Result(Code.INVALID)
    if read.length and write.length and max(read.start, write.start) < min(
        read.start + read.length, write.start + write.length
    ):
        return Result(Code.INVALID)

    stack = list(dynamic)
    emitted = []
    pc = 0
    while pc < SLOTS:
        op, operand = program[2 * pc:2 * pc + 2]
        pc += 1
        if op == Op.PUSH:
            stack.insert(0, operand)
            stack.pop()
        elif op == Op.ADD:
            total = sum(stack)
            if total > MAX_WORD:
                return Result(Code.OVERFLOW)
            stack[:] = [total, 0]
        elif op == Op.LOAD:
            index = stack[0]
            if index >= read.length:
                return Result(Code.BOUNDS)
            stack[0] = memory[read.start + index]
        elif op == Op.EMIT:
            if len(emitted) == write.length:
                return Result(Code.CAPACITY)
            emitted.append(stack.pop(0))
            stack.append(0)
        elif op == Op.SKIP_ZERO:
            pc += int(stack[0] == 0)
        elif op == Op.RETURN:
            memory[write.start:write.start + len(emitted)] = emitted
            return Result(Code.OK, len(emitted), stack[0])
        else:
            return Result(Code.REFUSED)
    return Result(Code.REFUSED)
