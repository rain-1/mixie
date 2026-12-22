"""Fault injection and small executions in upstream Rattle's machine semantics."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from bench import OUT, words
from proof import require


def negative():
    original = (OUT / "stair-cost/src/Lib.antt").read_text()
    changes = [
        ("seed", "seed = [ (pos 0)", "seed = [ (pos 1)", "seed-ok"),
        ("transition", "updates = [ (bin plus", "updates = [ (bin times", "checked-plan"),
        ("observation", "observations = [ (read (ask 0 0))",
         "observations = [ (read (ask 0 1))", "root"),
        ("source", "(bin smaller (read (ask", "(bin larger (read (ask", "checked-plan"),
        ("layout", "(read (slot 1))", "(read (slot 9))", "safe-layout"),
        ("residual", "(sub wrapping)", "(add wrapping)", "exact"),
    ]
    for name, old, new, theorem in changes:
        require(original.count(old) == 1, f"ambiguous mutation for {name}")
        bad = original.replace(old, new)
        reject(name, bad, theorem)

    # After one stride the second guard is still true. Neither it nor a
    # data-dependent comparison may be frozen for all future iterations.
    for name, depth in (("three-strides", 1), ("tilings-with-holes", 0)):
        src = (OUT / name / "src/Lib.antt").read_text()
        reject("early fixed point " + name, src + f"""
pub too-early : Ph.Stable plan {depth} (Ph.start plan)
too-early = refl
""", "too-early")


def reject(name, bad, theorem):
    with tempfile.TemporaryDirectory() as work:
        lib = words.project(Path(work), bad)
        lib.write_text(bad)
        r = subprocess.run(["antt", "check", lib.parent], capture_output=True, text=True)
        log = r.stdout + r.stderr
        require(r.returncode == 1 and "TypeMismatch" in log and f"in `{theorem}`" in log,
                f"expected rejection of {name} at {theorem}: {log[-1600:]}")
    print(f"Rejected corrupt {name} at {theorem}", flush=True)


def probe(name, xs, expected):
    dest = OUT / name
    with tempfile.TemporaryDirectory() as work:
        path = words.project(Path(work), "probe-dp-" + name)
        lib = json.loads((Path(work) / "antt-project.json").read_text())["name"]
        shutil.copyfile(words.HERE / "Probe.antt", path.with_name("Probe.antt"))
        cells = "[ " + ", ".join(str(x % 2**64) for x in xs) + " ]" if xs else "[]"
        args = f"{len(xs)} 0 {cells}"
        path.write_text(f"""pub mod Probe
from {lib}.Probe use probe
from std.Option use Option, some
""" + (dest / "src/Lib.antt").read_text() + f"""
abbrev pub original-answer : Option ℕ
original-answer = probe input {args}
abbrev pub residual-answer : Option ℕ
residual-answer = probe output {args}
""")
        words.run("antt", "check", path)
        # Reduce separately so the source dispatch and residual proofs do
        # not have to occupy the same normalization arena.
        for term in ("original-answer", "residual-answer"):
            result = words.run("antt", "nf", "--whole", "--process-memory", "3000MiB",
                               path, term).strip()
            require(result == f"some {expected}", f"{name}: {term} {result}")
    value = words.run(dest / "compiled", *map(str, xs))
    require(int(value) == expected, f"{name}: native {value}")
    print(f"{name}: source MIR, residual MIR and x86-64 returned {expected}", flush=True)


if __name__ == "__main__":
    import os
    with tempfile.TemporaryDirectory() as cache:
        os.environ["ANTT_CACHE_DIR"] = cache
        negative()
        probe("stair-cost", [10, 15], 10)
        probe("three-strides", [], 1)
        probe("three-strides", [0], 1)
        probe("three-strides", [0, 0, 0], 4)
        probe("climbing", [1, 1], 2)
        probe("trading", [1, 4], 3)
        probe("max-subarray", [-3, 5], 5)
        probe("decode-digits", [2], 1)
        probe("nonadjacent", [4], 4)
