"""Additional differential checks on the four demo binaries after generation."""
import argparse
import json
from pathlib import Path
from random import Random

from run import digest, require, run

MAX = 2**63 - 1


def reference(name, n, x):
    if n < 0 or not 0 <= x <= MAX:
        return "fallback"
    if name == "byte":
        if n > 4096:
            return "fallback"
        return (x % 256**n).to_bytes(n, "little").hex()
    if n > 1_000_000:
        return "fallback"
    for _ in range(n):
        if name == "first":
            y = x * 17 + 3
            x = y % 65521
        elif name == "second":
            y = (x + 91) * 19
            x = y % 4099
        elif name == "program":
            y = x * 7
            x = (y // 3) % 101
        else:
            raise ValueError(name)
        if y > MAX:
            return "fallback"
    return str(x)


def compare(work):
    rng = Random(61)
    suite, third = work / "suite", work / "third"
    a, b = [json.loads((d / "report.json").read_text()) for d in (suite, third)]
    require(a["compiler"] == b["compiler"] == digest(suite / "compiler.bin") ==
            digest(third / "compiler.bin"), "the compiler changed between programs")
    boundaries = {"first": (MAX - 3) // 17, "second": MAX // 19 - 91,
                  "program": MAX // 7, "byte": MAX}
    for name, last in boundaries.items():
        binary = (third if name == "program" else suite) / (name + "-native")
        manifest = b if name == "program" else a[name]
        require(digest(binary) == manifest["binary"], "binary changed")
        cap = 4096 if name == "byte" else 1_000_000
        cases = [(n, x) for n in (-1, 0, 1, 2, 13)
                 for x in (-1, 0, 1, last - 1, last, last + 1, MAX, MAX + 1)]
        cases.extend([(cap, 123), (cap + 1, 0)])
        cases.extend((rng.randrange(64 if name == "byte" else 2048), rng.getrandbits(i % 65))
                     for i in range(1024))
        lines = "".join(f"{n} {x}\n" for n, x in cases)
        actual = run([binary], input=lines).stdout.splitlines()
        require(len(cases) == len(actual), "dropped or added answers")
        for (n, x), answer in zip(cases, actual):
            require(answer == reference(name, n, x), f"{name} disagrees at {n} {x}")
        print(f"PASS {name} matched {len(cases)} independent reference results")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    compare(parser.parse_args().work.resolve())
