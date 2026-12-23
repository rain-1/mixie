"""Decode and execute version 2 linked bootstrap residuals."""

from collections import deque
from dataclasses import dataclass
from pathlib import Path
from struct import error as StructError, iter_unpack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "semantics"))
from reference import Code, MAX_WORD, Program, Result, Span, SpecializationRequest, WORDS, word
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation"))
from validator import validate


@dataclass(frozen=True)
class Variant:
    program: Program
    targets: tuple


@dataclass(frozen=True)
class LinkedProgram:
    request: SpecializationRequest
    variants: tuple

    @property
    def static(self):
        bound = dict(self.request.bindings)
        return tuple(kind for slot, kind in enumerate(self.request.program.static) if slot not in bound)


def _variant(words, count):
    if len(words) < 5 or words[0] != 1:
        raise ValueError("invalid variant image header")
    cursor = 5 + words[1]
    if cursor > len(words) or words[4] > WORDS:
        raise ValueError("invalid variant signature")
    normalized = list(words[:cursor])
    targets = []
    for _ in range(words[4]):
        if cursor + 2 > len(words):
            raise ValueError("truncated variant instruction")
        op, arity = words[cursor:cursor + 2]
        cursor += 2
        if arity > len(words) - cursor:
            raise ValueError("truncated variant operands")
        operands = words[cursor:cursor + arity]
        cursor += arity
        target = None
        if op == 11:
            if arity < 5 or operands[-1] >= count:
                raise ValueError("invalid linked call operands")
            target = operands[-1]
            operands = operands[:-1]
            op = 8
        normalized.extend((op, len(operands), *operands))
        targets.append(target)
    if cursor != len(words):
        raise ValueError("trailing variant words")
    return Variant(Program.from_words(normalized), tuple(targets))


def _validate_links(request, variants):
    root = request.program
    # Equal copies of the root share its identity in the emitter. Other
    # embedded program bindings keep their individual identities.
    images = {0: root}
    bindings = [None] * len(root.static)
    for slot, value in request.bindings:
        if isinstance(value, Program):
            identity = 0 if value == root else slot + 1
            images[identity] = value
            bindings[slot] = ("program", identity)
        else:
            bindings[slot] = ("word", value)
    origins = {0: (0, tuple(bindings))}
    pending = deque([0])
    while pending:
        index = pending.popleft()
        identity, bindings = origins[index]
        source = images[identity]
        variant = variants[index]
        program = variant.program
        if (source.static, source.inputs, source.registers, len(source.code)) != (
            program.static, program.inputs, program.registers, len(program.code)
        ):
            raise ValueError("variant signature differs from source")
        for original, instruction, target in zip(source.code, program.code, variant.targets):
            op, *args = original
            if instruction != original:
                if op == "static" and bindings[args[1]] is not None:
                    if instruction == ("const", args[0], bindings[args[1]][1]):
                        continue
                if op == "branch" and instruction in (("jump", args[1]), ("jump", args[2])):
                    continue
                raise ValueError("unsupported variant rewrite")
            if target is None:
                continue
            _, slot, _, count, *indices = args
            binding = bindings[slot]
            if binding is None:
                raise ValueError("linked call has no bound source")
            callee_identity = binding[1]
            callee = images[callee_identity]
            if callee.inputs != count or callee.static != tuple(source.static[i] for i in indices):
                raise ValueError("linked call signature differs from source")
            origin = (callee_identity, tuple(bindings[i] for i in indices))
            if target in origins:
                if origins[target] != origin:
                    raise ValueError("inconsistent linked variant origin")
            else:
                origins[target] = origin
                pending.append(target)
    if len(origins) != len(variants):
        raise ValueError("unreferenced variant")


def decode(payload):
    """Decode an exact word sequence or little-endian bytes from the emitter."""
    if isinstance(payload, (bytes, bytearray, memoryview)):
        try:
            payload = tuple(value for (value,) in iter_unpack("<Q", bytes(payload)))
        except StructError as error:
            raise ValueError("partial linked word") from error
    if not isinstance(payload, (list, tuple)) or len(payload) < 3 or not all(map(word, payload)):
        raise ValueError("invalid linked words")
    version, packet_size, count = payload[:3]
    cursor = 3 + packet_size
    if version != 2 or not 1 <= count <= (len(payload) - cursor) // 6:
        raise ValueError("invalid linked header")
    request = SpecializationRequest.from_words(payload[3:cursor])
    if count > request.variants:
        raise ValueError("variant count exceeds request")
    variants = []
    for _ in range(count):
        if cursor >= len(payload):
            raise ValueError("missing variant record")
        size = payload[cursor]
        cursor += 1
        if size > len(payload) - cursor:
            raise ValueError("truncated variant record")
        variants.append(_variant(payload[cursor:cursor + size], count))
        cursor += size
    if cursor != len(payload):
        raise ValueError("trailing linked words")
    _validate_links(request, variants)
    linked = LinkedProgram(request, tuple(variants))
    validate(linked)
    return linked


@dataclass
class _Frame:
    program: Program
    targets: tuple
    static: tuple
    registers: list
    destination: int = 0
    pc: int = 0


def _matches(signature, args):
    return len(signature) == len(args) and all(
        word(value) if kind == "word" else isinstance(value, Program)
        for kind, value in zip(signature, args)
    )


def evaluate(linked, remaining, dynamic, memory, read_span, write_span, *, steps):
    """Run a decoded residual, committing writes only on the outermost return."""
    if not (
        isinstance(linked, LinkedProgram) and word(steps)
        and isinstance(memory, list) and len(memory) == WORDS and all(map(word, memory))
        and isinstance(read_span, Span) and read_span.valid()
        and isinstance(write_span, Span) and write_span.valid()
        and _matches(linked.static, remaining)
    ):
        return Result(Code.INVALID)
    if read_span.length and write_span.length and (
        read_span.start < write_span.start + write_span.length
        and write_span.start < read_span.start + read_span.length
    ):
        return Result(Code.INVALID)
    root = linked.variants[0]
    if len(dynamic) != root.program.inputs or not all(map(word, dynamic)):
        return Result(Code.INVALID)
    bound = dict(linked.request.bindings)
    unbound = iter(remaining)
    static = tuple(bound[slot] if slot in bound else next(unbound)
                   for slot in range(len(root.program.static)))
    frames = [_Frame(root.program, root.targets, static,
                     list(dynamic) + [0] * (root.program.registers - len(dynamic)))]
    emitted = []
    for _ in range(steps):
        frame = frames[-1]
        registers = frame.registers
        pc = frame.pc
        op, *args = frame.program.code[pc]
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
            dest, slot, first, count, *indices = args
            callee = frame.static[slot]
            static = tuple(frame.static[index] for index in indices)
            if count != callee.inputs or not _matches(callee.static, static):
                return Result(Code.INVALID)
            target = frame.targets[pc] if frame.targets else None
            if target is None:
                program, targets = callee, ()
            else:
                variant = linked.variants[target]
                program, targets = variant.program, variant.targets
            frames.append(_Frame(program, targets, static,
                                 registers[first:first + count] + [0] * (program.registers - count),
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


def execute(payload, remaining, dynamic, memory, read_span, write_span, *, steps):
    """Decode and execute a raw residual, returning INVALID on codec failure."""
    try:
        linked = decode(payload)
    except ValueError:
        return Result(Code.INVALID)
    return evaluate(linked, remaining, dynamic, memory, read_span, write_span, steps=steps)
