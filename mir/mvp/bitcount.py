"""Specialize one bit counter twice, check both proofs and run the results."""
import argparse
import ctypes
import os
import random
import re
import tempfile
import textwrap
from dataclasses import replace
from itertools import zip_longest

import bootstrap
import execution
import stack
from compile import HERE, MIR
from frontend import Arg, Instruction, encode, need, parse

ROOT = MIR.parent / "out/bitcount"
SOURCE = HERE / "abstract/bitcount.word"
NAMES = ("generic", "ones", "zeros")
MASK = 2**64 - 1
SAMPLES = (0, 1, 13, 0xDEADBEEF, 1 << 63, 0xAAAAAAAAAAAAAAAA, MASK)


def inputs():
    # Bind only the operand of the first move. The optimizer gets the
    # entire loop in each case. BitDemo checks all three input tables.
    [(slots, code)] = parse(SOURCE.read_text())
    need(code[0] == Instruction(0, 5, Arg(2, True)), "expected mode = y")
    variants = {}
    for name, mode in zip(NAMES, (Arg(2, True), Arg(1), Arg(0)), strict=True):
        body = (replace(code[0], a=mode), *code[1:])
        variants[name] = f"Pipeline.compiled [ ({slots}, {encode(body)}) ]"
    return variants


def loop_body(name):
    """Show the generated code inside the loop guard with readable local names."""
    code = (ROOT / name / "compiled.c").read_text()
    start = code.index("if (v3) {\n") + len("if (v3) {\n")
    body = textwrap.dedent(code[start:code.index("        } else {", start)])
    names = {1: "x", 3: "flag", 5: "mode", 6: "count", 7: "left", 8: "bit"}
    body = re.sub(r"\bv(\d+)\b", lambda m: names[int(m[1])], body)
    body = re.sub(r"UINT64_C\((\d+)\)", r"\1", body)
    return body.replace("(1 & 63)", "1").splitlines()


def comparison():
    columns = [loop_body(name) for name in NAMES]
    rows = [("Runtime mode", "Fixed mode 1", "Fixed mode 0"),
            *zip_longest(*columns, fillvalue="")]
    return "\n".join("  ".join(f"{line:25}" for line in row).rstrip() for row in rows)


def load(name):
    entry = ctypes.CDLL(str(ROOT / name / "mixie.so")).compiled
    entry.argtypes = [ctypes.POINTER(bootstrap.Word), bootstrap.Word, bootstrap.Word]
    entry.restype = bootstrap.Word
    return entry


def execute(values, *, regression=False):
    generic, ones, zeros = map(load, NAMES)
    arena = (bootstrap.Word * 65536)()
    arena[0], arena[-1] = MASK, 123
    original = bytes(arena)

    def test(x, unused):
        expected = x.bit_count()
        pair = ones(arena, x, unused), zeros(arena, x, unused)
        need(pair == (generic(arena, x, 1), generic(arena, x, 0)) == (expected, 64 - expected),
             f"incorrect native bit counts for {x:#x}")
        return pair

    lines = ["               u64   ones   zeros"]
    for x in values:
        a, b = test(x, MASK)
        lines.append(f"{x:#018x}   {a:4}   {b:5}")
    if regression:
        rng = random.Random(191)
        for i in range(64):
            test(1 << i, 0)
            test(MASK ^ (1 << i), 1)
        for _ in range(1024):
            test(rng.getrandbits(64), rng.getrandbits(64))
    need(bytes(arena) == original, "counter modified the native arena")
    return "\n".join(lines)


def build():
    ROOT.mkdir(parents=True, exist_ok=True)
    report = ROOT / "result.txt"
    report.unlink(missing_ok=True)
    print("Building the importer, self-optimizing Mixie and specializing the bit counter…", flush=True)
    with tempfile.TemporaryDirectory() as cache:
        stack.run(ROOT, dict(os.environ, ANTT_CACHE_DIR=cache), inputs(), 3)
    execution.verify(ROOT, custom=True, bitcount=True)
    result = f"""
Mixie specialized one 64-bit loop into two verified MIR programs.
Both kernels checked the answer and unchanged arena for every u64 input.

Generated loop bodies (C rendering, local names restored)
{comparison()}

Native cross-check against the generic counter and Python bit_count()
{execute(SAMPLES, regression=True)}

The proof covers Rattle MIR. The GCC builds are tested separately.
"""
    report.write_text(result)
    print(result)
    print(f"Programs and proof project in {ROOT}")


def word(text):
    x = int(text, 0)
    if not 0 <= x <= MASK:
        raise argparse.ArgumentTypeError("expected an unsigned 64-bit integer")
    return x


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=word, nargs="+", help="run existing builds on decimal or hex inputs")
    args = parser.parse_args()
    if args.run:
        if not (ROOT / "result.txt").exists():
            parser.error("build and verify the counters first with make -C mir bitcount")
        print(execute(args.run))
    else:
        build()
