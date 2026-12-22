"""Cross-check indexed declarations, open MIR readback and compiled conversion."""
import json
from pathlib import Path
import tempfile

from test import negative
from test_arena import checked, project, vector
from test_dependent import build_harness
from test_globals import residual
from test_packed import pairs
from test_runtime import fixture, merge


def live(binary, lib):
    logs = list(map(json.loads, checked([binary, "vectors"]).splitlines()))
    types = [(level, nf) for tag, level, nf in (r for r in logs if r[0] == "type")]
    assert [level for level, _ in types] == [0, 1, 3]
    rows = [r for r in logs if r[0] != "type"]
    names = [f"trial{i}" for i in range(8)] + [
        "length", "rebuild", "count", "countMore", "copied", "copyMore", "nested", "applied",
        "matrix", "captured", "wide"
    ]
    assert [r[0] for r in rows] == names
    assert fixture(rows, names, "test_vectors.py") == Path("src/VectorImage.antt").read_text()
    text = """from Mixer.Dependent use verdict
from Mixer.Eliminator use vector-type
from Mixer.Globals use declare
from Mixer.Readback use validate
from Mixer.Resume use resume
from Mixer.Normalize use output-of
from Mixer.Packed use Image, image
from Mixer.Registry use key
from Mixer.VectorCheck use observe
from Prim.Native.Nat use ℕ
from native.Bool use eqb
from std.Bool use cond, true, false
from std.List use List, [], ◌∷◌
from std.Option use Option, some, none
from std.Path use refl, ◌≡◌
"""
    text += f"abbrev heap : Image\nheap = image {pairs(sorted(merge(rows).items()))}\n"
    text += """abbrev run : ℕ → Option (List ℕ)
run w = elim (validate 5200 192 heap w) [ some c ↦ output-of c.final | none ↦ none ]
abbrev opened : ℕ → Option (List ℕ)
opened w = elim (resume 5200 192 heap w) [ some c ↦ output-of c.final | none ↦ none ]
abbrev trial : ℕ → Image
trial r p = cond (eqb p (key 0 17)) (some r) (heap p)
pub length-ok : verdict (declare 192 heap 15) ≡ some true
length-ok = refl
pub rebuild-ok : verdict (declare 192 heap 16) ≡ some true
rebuild-ok = refl
"""
    for level, nf in types:
        text += (f"pub rule{level} : vector-type 5200 192 heap {14 << 32} {level} ≡ some {vector(nf)}\n"
                 f"rule{level} = refl\n")
    for name, root, _, _, nf in rows[8:]:
        action = "opened" if name in ("captured", "wide") else "run"
        text += f"pub {name} : {action} {root} ≡ some {vector(nf)}\n{name} = refl\n"
    compiled = [residual(name, "ProjectVectors") for name in ("bit-xs", "nat-ys")]
    for mask, (name, root, _, _, _) in enumerate(rows[:8]):
        ok = json.loads(checked([binary, "vectors", str(mask)]))
        assert ok is (mask in (0, 7)), mask
        assert compiled[mask >> 2][bool(mask & 2), bool(mask & 1)] == ok
        text += (f"pub {name} : observe 3200 128 (trial {root}) 17 ≡ some {str(ok).lower()}\n"
                 f"{name} = refl\n")
    lib.write_text(text)
    checked(["antt", "check", "--process-memory", "1800MiB", lib])
    print("Both vector definitions checked. Three eliminator types and eleven normal forms matched Rust.")
    print("All eight indexed checks agreed between the proved kernel, replay and generated MIR.")


def main():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled.")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        live(build_harness(tmp, "packed"), project(tmp))
    negative("Normalize", "save 31 (copy 27) (copy 8) (copy 26)",
             "save 31 (copy 28) (copy 8) (copy 26)", "under-cons", entry="VectorTests")
    negative("VectorCheck", "app (lam (lam (var 1))) a", "lam a",
             "coverage", entry="ProjectVectors")
    negative("Stream", "load (index 1 (copy 4))", "load (index 0 (copy 4))",
             "coverage", entry="ProjectVectors")
    print("AnTT refused a wrong recursive index, binder capture and a comparison reading only one side.")


if __name__ == "__main__":
    main()
