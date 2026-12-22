"""Cross-check raw Rust heap snapshots, proof-producing translation and MIR readback."""
import json
import re
from pathlib import Path
import tempfile

from test import negative, normal
from test_arena import checked, project, vector
from test_dependent import build_harness, kernel


def pairs(fields):
    return vector(f"({a}, {v})" for a, v in fields)


def relocate(rows):
    """Give the four lasting program roots stable addresses for the checked demo."""
    roots = {name: word for name, word, _, _ in rows[:4]}
    fields = {a: v for _, _, entries, _ in rows[:4] for a, v in entries}
    offset = (min(fields) & ~4095) - 4096
    seen = {}

    def visit(w):
        if not w & 0xA000:
            return w
        base = w >> 16
        if base not in seen:
            assert w & 0xE000 == 0x8000  # these four roots use only SHORT nodes
            seen[base] = (base - offset) << 16 | (w & 65535)
            for i in range(fields[base + 16] & 0xFFFFFFFF):
                at = base + 24 + 8*i
                fields[at] = visit(fields[at])
        return seen[base]

    roots = {name: visit(w) for name, w in roots.items()}
    return roots, [(a - offset, v) for a, v in sorted(fields.items())]


def fixture(rows):
    roots, fields = relocate(rows)
    text = """-- Relocated lasting roots from tests/packed.rs. test_packed.py checks
-- these words against a fresh heap, including flags and header metadata.
from Mixer.Packed use Image, image
from Prim.Native.Nat use ℕ
from std.List use [], ◌∷◌

"""
    for name, w in roots.items():
        text += f"abbrev pub {name} : ℕ\n{name} = {w}\n\n"
    text += "abbrev pub heap : Image\nheap = image [\n"
    text += ",\n".join(f"  ({a}, {v})" for a, v in fields)
    return text + ",\n]\n"


def terms():
    u = "(univ 0)"
    id_type = f"(ann (pi {u} {u}) (lam (var 0)))"
    want = {}
    for i, (goal, body) in enumerate([("goalA", "bodyX"), ("goalB", "bodyY")]):
        result = f"(app {id_type} (var {3-i}))"
        want[goal] = f"(pi {u} (pi {u} (pi (var 1) (pi (var 1) {result}))))"
        want[body] = f"(lam (lam (lam (lam (var {1-i})))))"
    first = "(lam (lam (var 1)))"
    want["flat"] = f"(app (app {first} {u}) (univ 1))"
    want["local"] = f"(app (lam (var 0)) (ann (univ 1) {u}))"
    want["neutral"] = "(lam (lam (lam (app (app (var 2) (app (lam (var 0)) (var 0))) (var 1)))))"
    want["capture"] = f"(lam (app {first} (var 0)))"
    return want


def compare(lib, rows):
    tests = """from Mixer.Closure use Term, ok, var, univ, ann, lam, pi, app
from Mixer.Packed use Image, image
from Mixer.Place use translate
from Mixer.Readback use validate
from Mixer.Normalize use output-of
from Prim.Native.Nat use ℕ
from std.List use List, [], ◌∷◌
from std.Option use Option, some, none
from std.Path use refl, ◌≡◌

abbrev tree : Image → ℕ → Option Term
tree m w = elim (translate 96 m w) [ ok c ↦ some c.term | _ ↦ none ]

abbrev run : Image → ℕ → Option (List ℕ)
run m w = elim (validate 640 32 m w) [ some c ↦ output-of c.final | none ↦ none ]
"""
    expected = terms()
    assert len(rows) == 16
    assert {w & 0xe000 for _, w, _, _ in rows} == {0x8000, 0x6000, 0xe000}
    assert any(a % 8 == 4 for _, _, fields, _ in rows for a, _ in fields)
    for start in [0, 8]:
        assert {r[0] for r in rows[start:start+8]} == expected.keys()
    for i, (name, word, fields, nf) in enumerate(rows):
        tests += f"abbrev m{i} : Image\nm{i} = image {pairs(fields)}\n"
        tests += f"pub syntax{i} : tree m{i} {word} ≡ some {expected[name]}\nsyntax{i} = refl\n"
        tests += f"pub nf{i} : run m{i} {word} ≡ some {vector(nf)}\nnf{i} = refl\n"
    lib.write_text(tests)
    checked(["antt", "check", lib])
    print("All 16 live packed roots matched the expected syntax and Rust head reduction.")


def captures(lib, rows):
    tests = """from Mixer.Closure use ok
from Mixer.Capture use capture
from Mixer.Packed use Image, image
from Prim.Native.Nat use ℕ
from std.List use [], ◌∷◌
from std.Option use Option, some, none
from std.Path use refl, ◌≡◌

abbrev project : Image → ℕ → ℕ → Option ℕ
project m w i = elim (capture m w i) [ ok c ↦ some c.level | _ ↦ none ]
"""
    assert [r[0] for r in rows] == ["mask", "sparse", "dense"]
    for mode, word, fields, levels in rows:
        tests += f"abbrev {mode} : Image\n{mode} = image {pairs(fields)}\n"
        assert len(levels) == 9
        for index, value in levels:
            want = "none" if value == 2**64 - 1 else f"some {value}"
            name = f"lookup{mode}{index}"
            tests += f"pub {name} : project {mode} {word} {index} ≡ {want}\n{name} = refl\n"
    lib.write_text(tests)
    checked(["antt", "check", lib])
    print("All 27 capture lookups agreed with the mask, sparse and dense Rust closures.")


def declarations(tmp):
    for i, body in enumerate(("x", "y")):
        code = normal("ProjectPacked", f"use-{body}")
        assert code.count("cond (copy 0)") == 1
        assert "load " not in code and "call " not in code
        leaves = [int(x) for x in re.findall(r"constant bool ([01])", code)]
        assert len(leaves) == 2
        for j, goal in enumerate(("A", "B")):
            path = tmp / "Choice.core.antt"
            path.write_text(f"""choose : (A B : Type 0) (x : A) (y : B) → (the (Type 0 → Type 0) (λ t. t)) {goal}
choose = λ A B x y. {body}
""")
            observed = [kernel(path, k) for k in ("proved", "new")]
            assert observed == [i == j, i == j] and leaves[1-j] == observed[0]
    print("Both kernels agreed with the compiled packed checker on all four declarations.")


def main():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled.")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        binary = build_harness(tmp, "packed")
        lib = project(tmp)
        rows = list(map(json.loads, checked([binary]).splitlines()))
        assert fixture(rows) == Path("src/Snapshot.antt").read_text()
        compare(lib, rows)
        captures(lib, list(map(json.loads, checked([binary, "captures"]).splitlines())))
        declarations(tmp)
    negative("Packed", "field m w (3 + i)", "field m w (4 + i)", "coverage", entry="ProjectPacked")
    negative("Place", "singleton i k (suc i) a.next", "singleton i k a.next (suc i)",
             "coverage", entry="ProjectPacked")
    negative("Normalize", "push (imm 8192) (copy 11)", "push (imm 8192) (imm 0)", "neutral")
    print("AnTT refused a shifted child offset, swapped columns and a captured fresh level.")


if __name__ == "__main__":
    main()
