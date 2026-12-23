"""Check transaction boundaries on frozen projection graphs."""
from pathlib import Path
import sys

BOOTSTRAP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BOOTSTRAP / part) for part in ("futamura", "first")]
from backend import OUT, apply, native, unpack
from interpreter import INTERPRETER, Op, SLOTS
from reference import Code, Span, WORDS
from runner import decode, evaluate


def refuses(closure, argument, capacity, work, message):
    try:
        apply(closure, argument, capacity, work)
    except ValueError as exc:
        # apply checks every output word for the canary on a zero-use refusal.
        assert str(exc) == message, (str(exc), message)
    else:
        raise AssertionError(f"expected {message}")


def check():
    subject = unpack((OUT / "s.bin").read_bytes())
    cogen = unpack((OUT / "cogen.bin").read_bytes())
    image = INTERPRETER.to_words()
    _, slots, _, registers, instructions = image[:5]
    prepared = 5 + len(image) + 3 * slots

    # project.rt bind guard and closure framing.
    bind_capacity = 3 + len(subject) + prepared
    bind_work = 3 * len(subject) + 10 + 2 * subject[1] + len(image) + 101
    compiler = apply(cogen, image, bind_capacity, bind_work)
    assert len(compiler) == bind_capacity
    assert native(subject, image) == compiler
    refuses(cogen, image, bind_capacity - 1, bind_work, "refusal 3")
    refuses(cogen, image, bind_capacity, bind_work - 1, "refusal 6")
    refuses(cogen[:-1], image, bind_capacity, bind_work, "incomplete closure")

    # RETURN reaches the first five opcode comparisons and terminates.
    # Their five-word branches become three-word jumps. Static word loads
    # become same-width constants. The residual keeps every instruction slot.
    program = [word for _ in range(SLOTS) for word in (int(Op.RETURN), 0)]
    residual_capacity = 3 + prepared + 1 + len(image) - 2 * (int(Op.RETURN) + 1)
    # template.rt compile stages a full output-sized slice in work.
    fixed_work = prepared + (1 + 2 * slots) + 2 * slots + instructions * (1 + 2 * registers) + 2 * instructions
    residual_work = fixed_work + residual_capacity
    residual = apply(compiler, program, residual_capacity, residual_work)
    assert len(residual) == residual_capacity
    linked = decode(residual)
    memory = [97] * WORDS
    result = evaluate(linked, (), (42,), memory, Span(0, 0), Span(0, 0), steps=1000)
    assert (result.code, result.written, result.value) == (Code.OK, 0, 42)
    assert memory == [97] * WORDS
    refuses(compiler, program, residual_capacity - 1, residual_work, "refusal 3")
    refuses(compiler, program, residual_capacity, residual_work - 1, "refusal 6")
    refuses(compiler, program[:-1], residual_capacity, residual_work, "refusal 1")
    refuses(compiler[:-1], program, residual_capacity, residual_work, "incomplete closure")

    print(f"cogen: output={bind_capacity}, work={bind_work}")
    print(f"compiler: output={residual_capacity}, work={residual_work}")


if __name__ == "__main__":
    check()
