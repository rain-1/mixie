"""Optimize the recursive Climbing Stairs program and check both MIR runs."""
import ast
import ctypes
import math
import os
import re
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

pub linked : P.decode (num live.result) (memory live.out.bs) ≡ output
linked = installed ∙ exported

pub result : (bs : Bytes) (n y : ℕ) → n ≤ 45 → Word y →
    Comparison Client.raw output bs n y (ways n)
result bs n y h w = rw (← linked, installed) (climbing bs n y h w)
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


def load(name, root=ROOT):
    fn = ctypes.CDLL(str(root / name / "mixie.so")).compiled
    fn.argtypes = [ctypes.POINTER(bootstrap.Word), bootstrap.Word, bootstrap.Word]
    fn.restype = bootstrap.Word
    return fn


def rewrite():
    analyzer, transform = load("analyzer"), load("pattern")

    def analyze(name):
        source = (ROOT / name / "src/Lib.antt").read_text()
        supplied, returned = (ast.literal_eval(re.search(rf"^{key} = (.+)$", source, re.M)[1])
                              for key in ("supplied", "returned"))
        arena = (bootstrap.Word * 65536)()
        arena[1:len(supplied) + 1] = supplied
        cursor = analyzer(arena, len(supplied), 3)
        need(arena[cursor:] == returned, f"analyzer disagrees on {name}")
        return arena, cursor

    def unchanged(arena, cursor):
        snapshot = bytes(arena)
        need(transform(arena, cursor, 0) == cursor and bytes(arena) == snapshot,
             "declined rewrite changed cursor or memory")

    # Apply the rebuilt pass to its own analyzer output.
    own, pos = analyze("pattern")
    unchanged(own, pos)
    print(f"Self-application preserved all {65536 - pos} words and the whole arena.", flush=True)

    # The analyzer and pass share a single physical block.
    mem, start = analyze("client")
    original = mem[start:]
    snapshot = bytes(mem)
    end = transform(mem, start, 0)
    need((start, end) == (65444, 65461), "unexpected recurrence layout")
    need(bytes(mem)[:8 * end] == snapshot[:8 * end], "store below output")
    result = mem[end:]
    unchanged(mem, end)
    print(f"Executable MIR rewrote {len(original)} words into {len(result)} words.", flush=True)

    # Change every fixed word separately and try malformed seed halves.
    halves = (75, 76, 56, 57)
    for i, word in enumerate(original):
        for bad in ((7, 2**32 + 8) if i in halves else (word ^ 1,)):
            mem[start:] = original
            mem[start + i] = bad
            unchanged(mem, start)
    mem[start:] = original
    for wrong in (0, start - 1, start + 1, 65536, 2**64 - 1):
        unchanged(mem, wrong)

    # Distinct and boundary fields catch swaps and stale reads on overlap.
    for a, b in ((0, 1), (2**64 - 1, 0), (0x123456789ABCDEF0, 0xFEDCBA9876543210)):
        mem[start:] = original
        expected = result.copy()
        fields = (*divmod(a, 2**32), *divmod(b, 2**32))
        for i, j, x in zip(halves, (65, 66, 55, 56), fields, strict=True):
            mem[start + i] = expected[j] = x + 8
        need(transform(mem, start, 2**64 - 1) == end and mem[end:] == expected,
             "incorrect seed substitution")
    return result


def render(lib, source):
    lib.write_text(source)
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        trees = backend.decode(reflect.normal(lib, "bodies", env))
        layout = [(int(n), None) for n in backend.decode(reflect.normal(lib, "slots", env))]
        rows = backend.decode(reflect.normal(lib, "rows", env))
    need(len(layout) == len(trees) == 1, "expected one generated function")
    table = function_table(layout, trees)
    lib.write_text(source + table + EXPORT)
    return layout, trees, table, rows


def finish(root, work, claims, layout, trees, table, rows):
    execution.recheck(work, claims, custom=True)
    (root / "rolling.mir").write_text(table.split("output = ", 1)[1].strip() + "\n")
    return bootstrap.native(root, layout, trees), [tuple(map(int, row)) for row in rows]


def generate():
    work, claims = execution.prepare(ROOT, custom=True, extra_clients={"Pattern": "pattern"})
    lib = work / "src/StairDemo.antt"
    with (work / "src/Lib.antt").open("a") as entry:
        entry.write("pub mod StairDemo\n")
    checks, negative = regressions()
    image = "use Mixer.ReflectCodec as Codec\n" + reflect.returned(rewrite())
    source = HEADER + (HERE / "abstract/StairDemo.antt").read_text().replace("-- IMAGE", image) + checks
    layout, trees, table, rows = render(lib, source)
    claims.extend("Execution.StairDemo." + name for name in
                  ["fixed", "rebuilt", "self", "live", "installed", "linked", "executed", "decoded",
                   "counting", "recognized", "generated", "replay", "exported", "result", *negative])
    claims.extend(["Execution.Pattern.exported", "Mixer.Pattern.layout", "Mixer.Pattern.sound",
                   "Mixer.Pattern.complete", "Mixer.PatternWrite.emit", "Mixer.PatternRead.run",
                   "Mixer.PatternResult.execute", "Mixer.PatternResult.produce", "Mixer.PatternChain.valid",
                   "Mixer.PatternChain.follow", "Mixer.PatternChain.read", "Mixer.PatternChain.compare",
                   "Mixer.PatternChain.skip", "Execution.Client.exported", "Mixer.StairPass.sound", "Mixer.StairPass.fires",
                   "Mixer.StairResult.unchanged", "Mixer.StairResult.correct", "Mixer.StairResult.climbing",
                   "Mixer.StairRun.tree", "Mixer.StairRun.loop", "Mixer.StairSpec.exact",
                   "Mixer.StairSpec.stairs", "Mixer.StairSpec.growth", "Mixer.StairSpec.upper",
                   "Mixer.SoloSteps.timed", "Mixer.StairSpec.example", "Mixer.StairSpec.strict",
                   "Mixer.StairSpec.largest", "Mixer.Climbs.range",
                   "Mixer.Climbs.unique", "Mixer.Climbs.covers"])
    return finish(ROOT, work, claims, layout, trees, table, rows)


def count(n):
    # Choose the positions of k double steps among n-k moves.
    return sum(math.comb(n - k, k) for k in range(n // 2 + 1))


def execute(rolling, rows, *, root=ROOT):
    recursive = load("client", root)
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
        stack.run(ROOT, dict(os.environ, ANTT_CACHE_DIR=cache),
                  {"client": raw, "pattern": "Rec.table"}, 3, imports="use Mixer.PatternMIR as Rec\n")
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
