"""Run ABI fixtures and replay the proof in both stock kernels."""

import os
from pathlib import Path
import runpy
import subprocess
import tempfile

from arena import Code, MAX_WORD, Result, Span, WORDS, checked_add, run
from reference import Program, evaluate


HERE = Path(__file__).resolve().parent
CLAIMS = ("load-address", "write-address", "outside-prefix", "borrowed-preserved")


def fixture(name, body, read, write, result, *, source=(), output=(), program=None):
    before = [0xDEADBEEFCAFEBABE] * WORDS
    before[read.start:read.start + len(source)] = source
    memory = before.copy()
    actual = run(memory, read, write, body)
    assert actual == result, (name, actual)
    expected = before.copy()
    expected[write.start:write.start + len(output)] = output
    assert memory == expected, name

    if program is not None:
        memory = before.copy()
        actual = evaluate(program, (), (), memory, read, write, steps=32)
        assert actual == result and memory == expected, (name, actual)


def copy_two(io):
    io.emit(io.load(0))
    io.emit(io.load(1))
    return 17


def overflow(io):
    io.emit(17)
    return checked_add(MAX_WORD, 1)


def empty(io):
    assert io.input_length == 0
    return 17


def empty_load(io):
    return io.load(0)


def abort(io):
    io.emit(17)
    io.refuse()


def budget(io):
    io.emit(17)
    io.exhaust_budget()


def test():
    copy_program = Program((), 0, 3, (
        ("const", 0, 0), ("load", 1, 0), ("emit", 1),
        ("const", 0, 1), ("load", 1, 0), ("emit", 1),
        ("const", 2, 17), ("return", 2),
    ))
    overflow_program = Program((), 0, 3, (
        ("const", 0, 17), ("emit", 0), ("const", 0, MAX_WORD),
        ("const", 1, 1), ("add", 2, 0, 1), ("return", 2),
    ))
    fixture("overlap", copy_two, Span(10, 2), Span(11, 2), Result(Code.INVALID),
            source=(7, 8), program=copy_program)
    fixture("input at arena end", empty, Span(WORDS, 0), Span(WORDS, 0),
            Result(Code.OK, 0, 17))
    fixture("empty load", empty_load, Span(WORDS, 0), Span(0, 1), Result(Code.BOUNDS))
    fixture("adjacent spans", copy_two, Span(10, 2), Span(12, 3), Result(Code.OK, 2, 17),
            source=(7, 8), output=(7, 8), program=copy_program)
    fixture("one word short", copy_two, Span(10, 2), Span(WORDS - 1, 1),
            Result(Code.CAPACITY), source=(7, 8), program=copy_program)
    fixture("overflow after emit", overflow, Span(0, 0), Span(2, 1), Result(Code.OVERFLOW),
            program=overflow_program)
    fixture("invalid span", empty, Span(WORDS, 1), Span(0, 1), Result(Code.INVALID))
    fixture("refused after emit", abort, Span(0, 0), Span(2, 1), Result(Code.REFUSED))
    fixture("budget after emit", budget, Span(0, 0), Span(2, 1), Result(Code.BUDGET))

    # Use the independent complete-route Frog oracle on a minimum of 2**64.
    route_costs = runpy.run_path(str(HERE.parents[1] / "frog-oracle/check.py"))["route_costs"]

    def frog(io):
        heights = tuple(io.load(i) for i in range(io.input_length))
        cost = min(route_costs(heights))
        high, low = divmod(cost, 1 << 64)
        io.emit(high)
        return low

    fixture("wide Frog", frog, Span(8, 4), Span(WORDS - 1, 1), Result(Code.OK, 1, 0),
            source=(0, 1 << 63, 1 << 63, 0), output=(1,))
    print("PASS 10 ABI fixtures", flush=True)


def proof():
    with tempfile.TemporaryDirectory(prefix="bootstrap-abi-") as directory:
        cache = Path(directory)
        env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
        subprocess.run(["antt", "check", HERE / "src"], env=env, check=True)
        flags = [arg for claim in CLAIMS for arg in ("--show", f"SolBootstrapABI.{claim}")]
        report = subprocess.run(
            ["antt-core", "--kernel", "both", "--allow-native-ext", "nat", *flags, cache],
            env=env, check=True, stdout=subprocess.PIPE, text=True,
        ).stdout
        lines = [line for line in report.splitlines() if line.startswith("-- it rests on ")]
        assert len(lines) == len(CLAIMS), report
        assert all(line.endswith("; axioms: none") for line in lines), lines
    print(f"PASS {len(CLAIMS)} AnTT declarations in both kernels, zero axioms")


if __name__ == "__main__":
    test()
    proof()
