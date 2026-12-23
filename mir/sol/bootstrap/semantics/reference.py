"""Version 1 bootstrap image and reference execution contract."""

from dataclasses import dataclass
from enum import IntEnum


WORDS = 65536
MAX_WORD = (1 << 64) - 1


class Code(IntEnum):
    OK = 0
    INVALID = 1
    BOUNDS = 2
    CAPACITY = 3
    OVERFLOW = 4
    REFUSED = 5
    BUDGET = 6


@dataclass(frozen=True)
class Span:
    start: int
    length: int

    def valid(self):
        return (
            type(self.start) is int and type(self.length) is int
            and 0 <= self.start <= WORDS
            and 0 <= self.length <= WORDS - self.start
        )


@dataclass(frozen=True)
class Result:
    code: Code
    written: int = 0
    value: int = 0


# r = word register, w = literal word, j = instruction index,
# u/p = static parameter of the indicated type.
OPS = {
    "const": "rw",
    "static": "ru",
    "add": "rrr",
    "eq": "rrr",
    "load": "rr",
    "emit": "r",
    "jump": "j",
    "branch": "rjj",
    "call": "rpww",  # destination, program parameter, first register, count
    "return": "r",
    "refuse": "",
}
OP_NAMES = tuple(OPS)


def word(value):
    return type(value) is int and 0 <= value <= MAX_WORD


@dataclass(frozen=True)
class Program:
    static: tuple
    inputs: int
    registers: int
    code: tuple

    def __post_init__(self):
        if not (
            isinstance(self.static, tuple) and len(self.static) <= WORDS
            and all(kind in ("word", "program") for kind in self.static)
            and word(self.inputs) and word(self.registers)
            and self.inputs <= self.registers <= WORDS
            and isinstance(self.code, tuple) and 0 < len(self.code) <= WORDS
        ):
            raise ValueError("invalid image header")
        for pc, instruction in enumerate(self.code):
            if not isinstance(instruction, tuple) or not instruction:
                raise ValueError("invalid instruction")
            op, *args = instruction
            if type(op) is not str or op not in OPS or len(args) < len(OPS[op]):
                raise ValueError("invalid opcode or operands")
            if op != "call" and len(args) != len(OPS[op]):
                raise ValueError("trailing operands")
            for kind, arg in zip(OPS[op], args):
                if not word(arg):
                    raise ValueError("invalid operand word")
                if kind == "r" and arg >= self.registers:
                    raise ValueError("invalid register")
                if kind == "j" and arg >= len(self.code):
                    raise ValueError("invalid jump target")
                if kind in "up" and (
                    arg >= len(self.static)
                    or self.static[arg] != {"u": "word", "p": "program"}[kind]
                ):
                    raise ValueError("ill-typed static operand")
            if op == "call":
                first, count = args[2:4]
                if first + count > self.registers or any(
                    not word(index) or index >= len(self.static) for index in args[4:]
                ):
                    raise ValueError("invalid argument list")
            if pc + 1 == len(self.code) and op not in ("jump", "branch", "return", "refuse"):
                raise ValueError("execution can fall out of image")

    @classmethod
    def from_json(cls, image):
        if set(image) != {"version", "static", "inputs", "registers", "code"} or not (
            type(image["version"]) is int and image["version"] == 1
        ):
            raise ValueError("unknown image format")
        return cls(tuple(image["static"]), image["inputs"], image["registers"],
                   tuple(tuple(instruction) for instruction in image["code"]))

    def to_words(self):
        words = [1, len(self.static), self.inputs, self.registers, len(self.code)]
        words.extend(int(kind == "program") for kind in self.static)
        for op, *args in self.code:
            words.extend((OP_NAMES.index(op), len(args), *args))
        return words

    @classmethod
    def from_words(cls, words):
        if len(words) < 5 or not all(word(value) for value in words):
            raise ValueError("invalid image words")
        version, count, inputs, registers, code_count = words[:5]
        if version != 1 or count > WORDS or count > len(words) - 5 or code_count > WORDS:
            raise ValueError("invalid image header")
        kinds = words[5:5 + count]
        if any(kind > 1 for kind in kinds):
            raise ValueError("invalid static type")
        cursor = 5 + count
        code = []
        for _ in range(code_count):
            if cursor + 2 > len(words):
                raise ValueError("truncated instruction header")
            op, count = words[cursor:cursor + 2]
            cursor += 2
            if op >= len(OP_NAMES) or count > len(words) - cursor:
                raise ValueError("invalid instruction header")
            code.append((OP_NAMES[op], *words[cursor:cursor + count]))
            cursor += count
        if cursor != len(words):
            raise ValueError("trailing image words")
        return cls(tuple(("word", "program")[kind] for kind in kinds),
                   inputs, registers, tuple(code))


def _arguments(program, static_args, dynamic_args):
    return (
        isinstance(program, Program)
        and len(static_args) == len(program.static)
        and all(
            word(value) if kind == "word" else isinstance(value, Program)
            for kind, value in zip(program.static, static_args)
        )
        and len(dynamic_args) == program.inputs and all(map(word, dynamic_args))
    )


@dataclass
class _Frame:
    program: Program
    static: tuple
    registers: list
    pc: int = 0
    destination: int = 0


def evaluate(program, static_args, dynamic_args, memory, read_span, write_span, *, steps):
    """Run a bounded word program. Commit the emitted prefix only on success."""
    if not (
        word(steps) and _arguments(program, static_args, dynamic_args)
        and isinstance(memory, list) and len(memory) == WORDS and all(map(word, memory))
        and isinstance(read_span, Span) and read_span.valid()
        and isinstance(write_span, Span) and write_span.valid()
    ):
        return Result(Code.INVALID)
    if read_span.length and write_span.length and (
        read_span.start < write_span.start + write_span.length
        and write_span.start < read_span.start + read_span.length
    ):
        return Result(Code.INVALID)
    frames = [_Frame(program, tuple(static_args),
                     list(dynamic_args) + [0] * (program.registers - program.inputs))]
    emitted = []
    for _ in range(steps):
        frame = frames[-1]
        registers = frame.registers
        op, *args = frame.program.code[frame.pc]
        frame.pc += 1
        if op == "const":
            registers[args[0]] = args[1]
        elif op == "static":
            registers[args[0]] = frame.static[args[1]]
        elif op == "add":
            value = registers[args[1]] + registers[args[2]]
            if value > MAX_WORD:
                return Result(Code.OVERFLOW)
            registers[args[0]] = value
        elif op == "eq":
            registers[args[0]] = int(registers[args[1]] == registers[args[2]])
        elif op == "load":
            index = registers[args[1]]
            if index >= read_span.length:
                return Result(Code.BOUNDS)
            registers[args[0]] = memory[read_span.start + index]
        elif op == "emit":
            if len(emitted) == write_span.length:
                return Result(Code.CAPACITY)
            emitted.append(registers[args[0]])
        elif op == "jump":
            frame.pc = args[0]
        elif op == "branch":
            frame.pc = args[1] if registers[args[0]] else args[2]
        elif op == "call":
            dest, callee_index, first, count, *indices = args
            callee = frame.static[callee_index]
            static = tuple(frame.static[index] for index in indices)
            dynamic = registers[first:first + count]
            if not _arguments(callee, static, dynamic):
                return Result(Code.INVALID)
            frames.append(_Frame(callee, static, dynamic + [0] * (callee.registers - count),
                                 destination=dest))
        elif op == "return":
            value = registers[args[0]]
            frames.pop()
            if not frames:
                first = write_span.start
                memory[first:first + len(emitted)] = emitted
                return Result(Code.OK, len(emitted), value)
            frames[-1].registers[frame.destination] = value
        else:
            return Result(Code.REFUSED)
    return Result(Code.BUDGET)


@dataclass(frozen=True)
class SpecializationRequest:
    """Input span of the specializer entry point, in version 1 word format."""

    program: Program
    bindings: tuple
    steps: int
    variants: int

    def __post_init__(self):
        if not isinstance(self.program, Program) or not word(self.steps) or not word(self.variants):
            raise ValueError("invalid request header")
        if not isinstance(self.bindings, tuple) or not all(
            isinstance(binding, tuple) and len(binding) == 2 for binding in self.bindings
        ):
            raise ValueError("expected immutable slot and value pairs")
        previous = -1
        for index, value in self.bindings:
            if not word(index) or not previous < index < len(self.program.static):
                raise ValueError("invalid binding index")
            valid = (word(value) if self.program.static[index] == "word"
                     else isinstance(value, Program))
            if not valid:
                raise ValueError("ill-typed binding")
            previous = index

    def to_words(self):
        image = self.program.to_words()
        words = [1, self.steps, self.variants, len(image), len(self.bindings), *image]
        for index, value in self.bindings:
            payload = value.to_words() if isinstance(value, Program) else [value]
            words.extend((index, len(payload), *payload))
        if len(words) > WORDS:
            raise ValueError("request exceeds arena")
        return words

    @classmethod
    def from_words(cls, words):
        if not 5 <= len(words) <= WORDS or not all(word(value) for value in words):
            raise ValueError("invalid request words")
        version, steps, variants, image_count, count = words[:5]
        cursor = 5 + image_count
        if version != 1 or cursor > len(words) or count > (len(words) - cursor) // 3:
            raise ValueError("invalid request header")
        program = Program.from_words(words[5:cursor])
        bindings = []
        for _ in range(count):
            if cursor + 2 > len(words):
                raise ValueError("truncated binding header")
            index, size = words[cursor:cursor + 2]
            cursor += 2
            if index >= len(program.static) or size > len(words) - cursor:
                raise ValueError("invalid binding header")
            payload = words[cursor:cursor + size]
            cursor += size
            if program.static[index] == "program":
                value = Program.from_words(payload)
            elif size == 1:
                value = payload[0]
            else:
                raise ValueError("invalid word binding length")
            bindings.append((index, value))
        if cursor != len(words):
            raise ValueError("trailing request words")
        return cls(program, tuple(bindings), steps, variants)
