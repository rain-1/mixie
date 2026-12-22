"""Count condition evaluations in the two rendered loops before GCC optimization.

Instrumentation is separate from the published binary. Report dynamic guards
(including loop exits and startup), never infer runtime from syntax alone.
"""
import ctypes
from pathlib import Path
import tempfile

from proof import require
from checks import signed


def instrument(text, name):
    require(text.count("if (") == text.count("if (v3) {") > 0, "unexpected conditional")
    body = text.replace("if (v3) {", f"++{name}_tests; if (v3) {{")
    return f"#include <stdint.h>\nuint64_t {name}_tests;\n" + body.replace("compiled(", name + "(")


def compare(words, dest, env, signature, cases):
    lib = dest / "src/Lib.antt"
    def nf(expr):
        return words.run("antt", "nf", "--whole", lib, expr, env=env).strip()

    before, *startup, after = map(int, words.backend.decode(nf("costs")))
    require(before >= after and len(startup) <= 3, "unexpected schedule")
    stats = dict(before=before, startup=startup, after=after)
    if before == after:
        require(not startup, "startup without savings")
        return stats

    base = words.backend.native(words.backend.decode(nf("baseline")), signature)
    opt = (dest / "compiled.c").read_text()
    with tempfile.TemporaryDirectory() as work:
        paths = []
        for name, text in (("original", base), ("staged", opt)):
            path = Path(work) / (name + ".c")
            path.write_text(instrument(text, name))
            paths.append(path)
        so = Path(work) / "measure.so"
        words.run(*words.FLAGS, "-fPIC", "-shared", *paths, "-o", so)
        dll = ctypes.CDLL(str(so))

    word = ctypes.c_uint64
    def counter(name):
        run = getattr(dll, name)
        run.argtypes = [ctypes.POINTER(word), word, word]
        run.restype = word
        tests = word.in_dll(dll, name + "_tests")
        def call(xs):
            tests.value = 0
            memory = (word * 256)(*xs)
            answer = signed(run(memory, len(xs), 0))
            return answer, tests.value
        return call

    original, staged = counter("original"), counter("staged")
    totals = dict(cases=0, original=0, staged=0, fewer=0, more=0)
    for _, xs, _ in cases:
        a, b = original(xs)
        c, d = staged(xs)
        require(a == c, f"startup changed answer for {xs}")
        require(d <= b, f"extra condition evaluations for {xs}: {b} -> {d}")
        totals["cases"] += 1
        totals["original"] += b
        totals["staged"] += d
        totals["fewer"] += d < b
        totals["more"] += d > b
    stats["conditions"] = totals
    stats["rendered_bytes"] = [len(base), len(opt)]
    return stats
