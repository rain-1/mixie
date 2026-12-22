"""Cross-check the independent reader on examples from the 220-program suite."""
import json
from pathlib import Path
import tempfile

import audit
from bench import OUT as DP, words
from proof import require
from recurrence import HERE, OUT, compile_files, parse


def reject_sources():
    for tail in ["f(i)", "f(i - 1)", "f(i + xs[i])", "xs[i] if 1 else 2", "end(i) + 1",
                 "1 if end(i) else end(i)", "xs[-1]", "other(i + 1)", "f(i + 256)"]:
        try:
            parse(f"def f(i):\n    if end(i): return 0\n    return {tail}")
        except ValueError:
            continue
        raise AssertionError(f"reader accepted {tail}")


def main():
    reject_sources()
    paths = sorted((HERE / "examples").glob("*.rec"))
    references = {n: d[-1] for line in (DP / "tasks.jsonl").read_text().splitlines()
                  for n, _, d in [json.loads(line)] if d}
    compile_files(paths, references)
    for name, xs, answer in [
        ("nonadjacent", [2, 7, 9, 3, 1], 12),
        ("three-strides", [0] * 5, 13),
        ("stock-cooldown", [1, 2, 3, 0, 2], 3),
        ("decode-digits", [2, 2, 6], 3),
        ("frog-energy", [10, 30, 40, 20], 30),
    ]:
        dest = OUT / name
        require(int(words.run(dest / "compiled", *map(str, xs))) == answer, name)
    dest = OUT / "three-strides"
    original = (dest / "src/Lib.antt").read_text()
    require("Mix.optimize plan 3" in original, "missing optimizer")
    start = original.index("updates = [ (mux")
    bad = original[:start] + original[start:].replace("(lit (pos 1))", "(lit (pos 2))", 1)
    require(bad != original, "missing update literal")
    audit.reject("inferred slot update", bad, "discovered")
    # Two startup items are necessary. Check the fallback when the budget is one.
    with tempfile.TemporaryDirectory() as work:
        source = "from std.Option use some, none\n" + original + """
pub fallback : Mix.analyze plan 1 ≡ none
fallback = refl
pub full-depth : Mix.analyze plan 2 ≡ some 2
full-depth = refl
pub steady-cost : costs ≡ [ 2, 0, 0, 0 ]
steady-cost = refl
pub original-work : Cost.tests words64 plan (Ph.steady plan) [ 0, 0, 0 ] ≡ 9
original-work = refl
pub optimized-work : Cost.tests words64 plan phases [ 0, 0, 0 ] ≡ 4
optimized-work = refl
"""
        lib = words.project(Path(work), source)
        lib.write_text(source)
        words.run("antt", "check", lib.parent)
    print("Reader, discovery, fixed point and budget checks passed.")


if __name__ == "__main__":
    main()
