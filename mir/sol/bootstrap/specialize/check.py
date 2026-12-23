"""Feed validated B1 requests to the native Rattle specializer and run its returned words."""
import json
from pathlib import Path
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "out/specialize2"
sys.path.insert(0, str(HERE.parent / "residual"))
import runner
from reference import Program, Span, SpecializationRequest, WORDS, evaluate


def emit(request):
    words = request.to_words()
    if len(words) > 1024:
        raise ValueError("driver packet limit")
    raw = struct.pack(f"<{len(words)}Q", *words)
    proc = subprocess.run([OUT / "driver"], input=raw, stdout=subprocess.PIPE,
                          check=True, timeout=30)
    status, count, *output = map(int, proc.stdout.split())
    if count != len(output) or status and count:
        raise ValueError("invalid output cursor")
    return status, output


def compare(linked, static, dynamic, arena, read, write, steps):
    request = linked.request
    left, right = arena.copy(), arena.copy()
    bindings = dict(request.bindings)
    remaining = tuple(v for i, v in enumerate(static) if i not in bindings)
    if any(static[i] != value for i, value in bindings.items()):
        raise ValueError("inconsistent binding")
    expected = evaluate(request.program, static, dynamic, left, read, write, steps=steps)
    actual = runner.evaluate(linked, remaining, dynamic, right, read, write, steps=steps)
    if expected != actual or left != right:
        raise ValueError(f"{request}: {expected} differs from {actual} or arena mismatch")
    return int(actual.code)


def client():
    return Program(("word",), 1, 3, (
        ("static", 1, 0), ("branch", 1, 2, 7), ("branch", 0, 3, 7),
        ("const", 2, 0), ("load", 2, 2), ("emit", 2), ("return", 0), ("refuse",)))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["bash", HERE / "build.sh", OUT / "driver"], check=True)
    data = json.loads((HERE.parent / "semantics/fixtures.json").read_text())
    images = {name: Program.from_json(img) for name, img in data["images"].items()}
    cache = {}
    outputs = []

    def special(request):
        if request not in cache:
            status, words = emit(request)
            if status:
                raise ValueError(f"specialization failed with status {status}")
            linked = runner.decode(words)
            if linked.request != request:
                raise ValueError("substituted specialization request")
            cache[request] = linked
            outputs.append(words)
        return cache[request]

    total = 0
    codes = set()
    for case in data["cases"]:
        args = tuple(images[x["program"]] if isinstance(x, dict) else x for x in case["static"])
        arena = [0] * WORDS
        for address, value in case["arena"]:
            arena[address] = value
        for n in range(len(args) + 1):
            req = SpecializationRequest(images[case["program"]], tuple(enumerate(args[:n])), 100000, 8)
            code = compare(special(req), args, tuple(case["dynamic"]), arena,
                           Span(*case["read"]), Span(*case["write"]), case["steps"])
            if code != case["expected"]["code"]:
                raise ValueError(case["name"])
            codes.add(code)
            total += 1
    for mode in (0, 9):
        req = SpecializationRequest(client(), ((0, mode),), 100000, 1)
        linked = special(req)
        code = linked.variants[0].program.code
        if code[1] != ("jump", 2 if mode else 7) or code[2] != client().code[2]:
            raise ValueError("incorrect dispatch rewrite")
        for dynamic in (0, 3):
            for steps in range(9):
                for size in (0, 1):
                    for capacity in (0, 1):
                        compare(linked, (mode,), (dynamic,), [123] * WORDS, Span(0, size),
                                Span(2, capacity), steps)
                        total += 1
    if codes != set(range(7)):
        raise ValueError("missing status coverage")
    (OUT / "outputs.json").write_text(json.dumps(outputs) + "\n")
    print(f"{len(cache)} native residuals passed {total} whole-arena comparisons and all seven codes")


if __name__ == "__main__":
    main()
