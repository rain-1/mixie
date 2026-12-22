"""Cross-check the original tier answers, exact scan and signed x86-64 path."""
import ctypes
from functools import lru_cache
import random

from proof import require

MOD = 2 ** 64
SIGN = MOD // 2


def signed(x):
    return (x + SIGN) % MOD - SIGN


def evaluate(e, read, wrap):
    if not isinstance(e, list):
        return read(e) if isinstance(e, str) else e
    op = e[0]
    if op in ("head", "call", "empty", "present"):
        return read(e)

    def arg(i):
        return evaluate(e[i], read, wrap)

    if op == "if":
        return arg(2) if arg(1) else arg(3)
    a, b = arg(1), arg(2)
    if op == "<":
        return a < b
    if op == "=":
        return a == b
    if op == "min":
        return min(a, b)
    if op == "max":
        return max(a, b)
    if op == "+":
        v = a + b
    elif op == "-":
        v = a - b
    elif op == "*":
        v = a * b
    else:
        raise ValueError(op)
    return signed(v) if wrap else v


def scan(plan, xs):
    """Apply the proposed simultaneous updates with unbounded Python integers."""
    state = plan.seed
    for item in reversed(xs):
        def read(ref):
            return item if ref == "item" else state[int(ref[1:])]
        state = [evaluate(e, read, False) for e in plan.updates]
    return state[0]


def source(plan, xs, wrap=True):
    """Original recurrence, independent of slots. Offsets saturate as in Summary.history."""
    @lru_cache(None)
    def call(i, cursor):
        def read(ref):
            if ref[0] == "call":
                return call(plan.ids[tuple(ref[1])], min(len(xs), cursor + ref[2]))
            at = cursor + ref[1]
            if ref[0] == "head":
                return xs[at] if at < len(xs) else 0
            return (at >= len(xs)) if ref[0] == "empty" else (at < len(xs))
        return evaluate(plan.table[i], read, wrap)

    try:
        return call(0, 0)
    finally:
        call.cache_clear()


def extra_cases():
    rng = random.Random(1999)
    edge = [-SIGN, -1, 0, 1, SIGN - 1]
    yield []
    yield edge
    for n in (1, 2, 3, 5, 16, 33, 64, 128, 255, 256):
        for _ in range(3):
            yield rng.choices(edge, k=n)
            yield [rng.randrange(-SIGN, SIGN) for _ in range(n)]


def test(path, plan, cases):
    word = ctypes.c_uint64
    compiled = ctypes.CDLL(str(path)).compiled
    compiled.restype = word
    compiled.argtypes = [ctypes.POINTER(word), word, word]

    def native(xs):
        require(len(xs) <= 256 and all(-SIGN <= x < SIGN for x in xs), "outside native input domain")
        mem = (word * 256)(*xs)
        before = bytes(mem)
        result = signed(compiled(mem, len(xs), 0))
        require(bytes(mem) == before, "input memory changed")
        expected = source(plan, xs)
        require(result == expected, f"native {result} vs recurrence {expected} for {xs}")
        return result

    differences = []
    for i, (kind, xs, expected) in enumerate(cases):
        exact = scan(plan, xs)
        require(exact == expected, f"scan {exact} vs tier {expected} for {xs}")
        actual = native(xs)
        if actual != expected:
            differences.append(dict(case=i, kind=kind, length=len(xs), exact=expected, native=actual))
    extra = 0
    for xs in extra_cases():
        native(xs)
        extra += 1
    return dict(slots=plan.size, tier_cases=len(cases), extra=extra, differences=differences)


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path
    from proof import Certificate

    parser = argparse.ArgumentParser(description="Run an exported summary with exact integer arithmetic.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("items", type=int, nargs="*")
    args = parser.parse_args()
    print(scan(Certificate(json.loads((args.folder / "proposal.json").read_text())), args.items))
