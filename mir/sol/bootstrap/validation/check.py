"""Exercise branch proof acceptance and structurally valid hostile rewrites."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "residual"))

from emitter.check import cases, linked, packet, variant
from runner import Program, decode


def reject(payload, diagnostic):
    try:
        decode(payload)
    except ValueError as error:
        assert diagnostic in str(error), error
    else:
        raise AssertionError("accepted an unproven branch jump")


def main():
    for _, status, payload, _ in cases():
        if status == 0:
            decode(payload)

    callee = Program(("word",), 1, 3, (
        ("static", 1, 0), ("add", 2, 1, 1), ("branch", 2, 3, 5),
        ("branch", 0, 4, 5), ("return", 0), ("refuse",),
    ))
    caller = Program(("program", "word", "word"), 1, 2, (
        ("call", 1, 0, 0, 1, 1), ("call", 1, 0, 0, 1, 2), ("return", 1),
    ))
    request = packet(caller, [(0, callee), (1, 0), (2, 1)], 3)
    entry = variant(caller, {0: [11, 6, 1, 0, 0, 1, 1, 1], 1: [11, 6, 1, 0, 0, 1, 2, 2]})
    zero = variant(callee, {2: [6, 1, 5]})
    nonzero = variant(callee, {2: [6, 1, 3]})
    decode(linked(request, [entry, zero, nonzero]))
    reject(linked(request, [entry, nonzero, nonzero]), "variant 1, instruction 2")
    reject(linked(request, [entry, zero, zero]), "variant 2, instruction 2")
    dynamic = variant(callee, {2: [6, 1, 3], 3: [6, 1, 4]})
    reject(linked(request, [entry, zero, dynamic]), "variant 2, instruction 3")

    loop = Program((), 0, 1, (
        ("branch", 0, 3, 1), ("const", 0, 1), ("jump", 0), ("return", 0),
    ))
    reject(linked(packet(loop, [], 1), [variant(loop, {0: [6, 1, 1]})]),
           "variant 0, instruction 0")
    print("B3 branch validation accepted emitter fixtures and rejected altered jumps")


if __name__ == "__main__":
    main()
