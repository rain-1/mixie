"""Compare the native rendering of the wide Frog arena MIR with Chez."""

import ctypes
from pathlib import Path
import runpy
import subprocess
import tempfile

import backend

from wide import HIGH_WORD, generate_body
from fixtures import cases


ORACLE = Path(__file__).resolve().parents[2] / "frog-oracle"
MAX_WORD = 2**64 - 1
SENTINEL = 0xDEADBEEFCAFEBABE


def check(compiled, mem, start, heights, expected):
    end = start + len(heights)
    mem[start:end] = heights
    if start:
        mem[start - 1] = SENTINEL
    if end < HIGH_WORD:
        mem[end] = SENTINEL
    mem[HIGH_WORD] = SENTINEL
    low = compiled(mem, start, len(heights))
    observed = (mem[HIGH_WORD] << 64) | low
    if observed != expected:
        raise AssertionError((start, len(heights), expected, observed))
    if mem[start:end] != list(heights):
        raise AssertionError("scan modified the input")
    if start and mem[start - 1] != SENTINEL:
        raise AssertionError("scan modified the word before the input")
    if end < HIGH_WORD and mem[end] != SENTINEL:
        raise AssertionError("scan modified the word after the input")


def main():
    vectors = list(cases("frog"))
    boundary = [(), (MAX_WORD,), (0, MAX_WORD, MAX_WORD, 0)]
    answers = runpy.run_path(str(ORACLE / "check.py"))["arena_answers"](boundary)
    if len(answers) != len(boundary):
        raise AssertionError("missing Chez answers")

    slots, body = generate_body()
    with tempfile.TemporaryDirectory(prefix="wide-frog-") as directory:
        source = Path(directory) / "frog.c"
        library = Path(directory) / "frog.so"
        source.write_text(backend.native([body], [(slots, body)]))
        subprocess.run(["cc", "-O2", "-shared", "-fPIC", source, "-o", library], check=True)
        compiled = ctypes.CDLL(str(library)).compiled
        word = ctypes.c_uint64
        compiled.argtypes = [ctypes.POINTER(word), word, word]
        compiled.restype = word
        mem = (word * (HIGH_WORD + 1))()
        for index, (heights, expected) in enumerate(vectors):
            start = (0, 123, HIGH_WORD - len(heights))[index % 3]
            check(compiled, mem, start, heights, expected)

        for heights, (expected, _) in zip(boundary, answers, strict=True):
            check(compiled, mem, HIGH_WORD - len(heights), heights, expected)
        # Every height is equal, so every path across the full arena costs zero.
        check(compiled, mem, 0, (MAX_WORD,) * HIGH_WORD, 0)

    print(f"Wide Frog arena matched Chez on {len(vectors) + len(answers)} cases and passed the full-arena case.")


if __name__ == "__main__":
    main()
