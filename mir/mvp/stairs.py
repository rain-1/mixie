"""Optimize the recursive Climbing Stairs program and check both MIR runs."""
import ctypes
import math
import os
import tempfile

import backend
import bootstrap
import execution
import reflect
import stack
from compile import HEADER, HERE, MIR, function_table
from frontend import need

ROOT = MIR.parent / "out/stairs"
SOURCE = HERE / "abstract/stairs.word"
EXPORT = """
pub exported : Pipeline.compiled program ≡ output
exported = refl

pub result : (bs : Bytes) (n y : ℕ) → n ≤ 45 → Word y →
    Comparison Client.raw output bs n y (ways n)
result bs n y h w = rw (← exported) (climbing bs n y h w)
"""


def regressions():
    # Keep the base cases intact while corrupting the recurrence.
    text = SOURCE.read_text()
    cases = [("subtract", "a + b", "a - b"),
             ("wrong_child", "x - 2", "x - 1"),
             ("other_argument", "main(q, y)", "main(q, x)")]
    checks = ""
    for name, old, new in cases:
        need(old in text, f"missing mutation site for {name}")
        code = reflect.module(text.replace(old, new))
        checks += f"""
abbrev {name} : Pipeline.Module
{name} = {code}
pub reject-{name} : DP.optimize {name} ≡ {name}
reject-{name} = refl
"""
    return checks, ["reject-" + name for name, _, _ in cases]


def generate():
    work, claims = execution.prepare(ROOT, custom=True)
    lib = work / "src/StairDemo.antt"
    with (work / "src/Lib.antt").open("a") as entry:
        entry.write("pub mod StairDemo\n")
    checks, negative = regressions()
    source = HEADER + (HERE / "abstract/StairDemo.antt").read_text() + checks
    lib.write_text(source)
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        trees = backend.decode(reflect.normal(lib, "bodies", env))
        layout = [(int(n), None) for n in backend.decode(reflect.normal(lib, "slots", env))]
        rows = backend.decode(reflect.normal(lib, "rows", env))
    need(len(layout) == len(trees) == 1, "expected one generated function")
    table = function_table(layout, trees)
    lib.write_text(source + table + EXPORT)
    claims.extend("Execution.StairDemo." + name for name in
                  ["counting", "recognized", "generated", "replay", "exported", "result", *negative])
    claims.extend(["Execution.Client.exported", "Mixer.StairPass.sound", "Mixer.StairPass.fires",
                   "Mixer.StairResult.unchanged", "Mixer.StairResult.correct", "Mixer.StairResult.climbing",
                   "Mixer.StairRun.tree", "Mixer.StairRun.loop", "Mixer.StairSpec.exact",
                   "Mixer.StairSpec.stairs", "Mixer.StairSpec.growth", "Mixer.StairSpec.upper",
                   "Mixer.SoloSteps.timed", "Mixer.StairSpec.example", "Mixer.StairSpec.strict",
                   "Mixer.StairSpec.largest", "Mixer.Climbs.range",
                   "Mixer.Climbs.unique", "Mixer.Climbs.covers"])
    execution.recheck(work, claims, custom=True)
    (ROOT / "rolling.mir").write_text(table.split("output = ", 1)[1].strip() + "\n")
    return bootstrap.native(ROOT, layout, trees), [tuple(map(int, row)) for row in rows]


def count(n):
    # Choose the positions of k double steps among n-k moves.
    return sum(math.comb(n - k, k) for k in range(n // 2 + 1))


def execute(rolling, rows):
    recursive = ctypes.CDLL(str(ROOT / "client/mixie.so")).compiled
    recursive.argtypes = rolling.argtypes
    recursive.restype = rolling.restype
    arena = (bootstrap.Word * 65536)()
    mask = 2**64 - 1
    arena[0], arena[-1] = mask, 123
    original = bytes(arena)
    for n in range(46):
        expected = count(n)
        for y in (0, mask):
            need(rolling(arena, n, y) == expected, f"wrong generated answer at {n}")
            if n <= 24:
                need(recursive(arena, n, y) == expected, f"wrong recursive answer at {n}")
    for n in (46, 92, 93, 94, 128, 256):
        need(rolling(arena, n, 7) == (count(n) & mask), f"wrong wrapping result at {n}")
    need(bytes(arena) == original, "native code changed the arena")
    need(rows and rows[-1][0] == 45, "missing largest example")
    lines = [" n        climbs    recursive steps    loop steps"]
    for n, answer, before, after in rows:
        need((answer, before, after) == (count(n), 6 * count(n) - 2, n + 4), "formula mismatch")
        lines.append(f"{n:2}  {answer:12,}  {before:17,}  {after:12,}")
    return "\n".join(lines)


def build():
    ROOT.mkdir(parents=True, exist_ok=True)
    report = ROOT / "result.txt"
    report.unlink(missing_ok=True)
    (ROOT / "rolling.mir").unlink(missing_ok=True)
    print("Running the self-optimized analyzer on Climbing Stairs…", flush=True)
    raw = "Pipeline.compiled " + reflect.module(SOURCE.read_text())
    with tempfile.TemporaryDirectory() as cache:
        stack.run(ROOT, dict(os.environ, ANTT_CACHE_DIR=cache), {"client": raw}, 3)
    print("Rewriting the returned recurrence and checking both MIR executions…", flush=True)
    result = execute(*generate())
    text = f"""
LeetCode 70 · Climbing Stairs
Rattle machine transitions on the proved returning paths, including halt

{result}

Native checks against independent binomial counts passed.
Recursive 0–24, generated 0–45 plus six larger inputs including u64 wrap.
The proofs cover MIR. GCC and native execution were tested separately.
"""
    report.write_text(text)
    print(text)


if __name__ == "__main__":
    build()
