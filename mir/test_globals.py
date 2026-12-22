"""Recheck live declarations, inferred telescopes and dependent methods."""
import itertools
import json
from pathlib import Path
import re
import tempfile

from test import negative, normal
from test_arena import checked, project, vector
from test_dependent import build_harness
from test_packed import pairs
from test_runtime import merge


def residual(name, module="ProjectMethods"):
    code = normal(module, name)
    assert re.findall(r"cond \(copy (\d+)\)", code) == ["0", "1", "1"], code
    assert "call " not in code and "load " not in code, code
    leaves = re.findall(r"return \(constant bool ([01])\)", code)
    # MIR prints the true arm before the false arm.
    return dict(zip(itertools.product((True, False), repeat=2), map(int, leaves), strict=True))


def run(binary, *args):
    return checked([binary, "runtime", *args]).splitlines()


def check_live(binary, lib):
    text = """from Mixer.Dependent use verdict
from Mixer.Eliminator use observe
from Mixer.Globals use declare
from Mixer.Methods use validate
from Mixer.Packed use Image, image
from Prim.Native.Nat use ℕ
from std.List use [], ◌∷◌
from std.Option use some, none
from std.Bool use true, false
from std.Path use refl, ◌≡◌

"""
    rows = [r for r in map(json.loads, run(binary)) if r[0] != "conv"]
    text += f"abbrev heap : Image\nheap = image {pairs(sorted(merge(rows).items()))}\n"
    for i in range(7, 13):
        text += f"pub def{i} : verdict (declare 192 heap {i}) ≡ some true\ndef{i} = refl\n"

    types = list(map(json.loads, run(binary, "types")))
    assert [(i, u) for i, u, _ in types] == list(itertools.product([3, 6], [0, 1, 3]))
    for i, u, nf in types:
        text += (f"pub ty{i}u{u} : observe 1800 96 heap {i << 32} {u} ≡ some {vector(nf)}\n"
                 f"ty{i}u{u} = refl\n")
    lib.write_text(text)
    checked(["antt", "check", "--process-memory", "1800MiB", lib])
    print("All six packed definitions checked. Six MIR telescopes matched Rust inference.")

    text += """
abbrev check : Image → std.Option.Option std.Bool.Bool
check m = elim (validate 960 64 m 12) [ some c ↦ some c.answer | none ↦ none ]
"""
    for order, name in enumerate(("nat-bit", "bit-nat")):
        compiled = residual(name)
        for low, high in itertools.product((False, True), repeat=2):
            mask = 4 * order + 2 * low + high
            line, = run(binary, str(mask))
            accepted, reads, entries = json.loads(line)
            assert accepted == (low == order and high != order), mask
            assert compiled[low, high] == accepted, mask
            want = str(accepted).lower()
            text += (f"abbrev m{mask} : Image\nm{mask} = image {pairs(sorted(reads + entries))}\n"
                     f"pub actual{mask} : check m{mask} ≡ some {want}\nactual{mask} = refl\n")
    lib.write_text(text)
    checked(["antt", "check", "--process-memory", "1800MiB", lib])
    print("The proved kernel, live method checks and residual MIR agreed on all eight definitions.")


def main():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled.")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        check_live(build_harness(tmp, "packed"), project(tmp))
    negative("Methods", "goal m p (k + 1) b", "goal m p k b", "coverage", entry="ProjectMethods")
    negative("Signature", "app (var 2) (var 0)", "app (var 2) (unary (k + 1) (var 0))",
             "dependent-recursion", entry="GlobalTests")
    print("AnTT refused a repeated branch and a hypothesis at the successor.")


if __name__ == "__main__":
    main()
