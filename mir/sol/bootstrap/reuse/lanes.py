"""Specialize the four fixed offsets of a complete wire block."""
from definitions import TABLE, command, project, require

HEADER = """from Prim.Native.Nat use ℕ, suc, ◌+◌, ◌*◌, ◌/◌
from std.List use List, ◌∷◌
from std.Path use ◌≡◌, refl, ap
from InstrTable.Bytes use to-le, length
from InstrTable.Checksum use Lanes, mix, checksum-state, lanes, finish, checksum
"""


def generate(probe):
    project(probe, "OpenOffsets", TABLE)
    src = probe/"src/Lib.antt"
    names = [f"b{i}" for i in range(32)]
    args = " ".join(names) + " xs"
    xs = "(" + " ∷ ".join(names) + " ∷ xs)"
    src.write_text(HEADER + "from InstrTable.Checksum use word-at\n" + "".join(
        f"abbrev pub lane{i} : {'ℕ → '*32}List ℕ → ℕ\nlane{i} {args} = word-at {i} {xs}\n"
        for i in range(4)))
    fields = []
    for i, label in enumerate("abcd"):
        nf = command("antt", "nf", src, f"lane{i}", cache=probe/"cache").stdout.strip()
        header = f"λ {args}. "
        require(nf.startswith(header) and "word-at" not in nf, "unexpected offset normal form")
        fields.append(f"{label} = mix l.{label} ({nf[len(header):]})")
    update = "(record { " + ";\n        ".join(fields) + " })"
    return HEADER + f"""
abbrev pub walk : ℕ → Lanes → List ℕ → Lanes
walk (suc n) l {xs} =
    walk n {update} xs
walk n l xs = lanes n l xs

pub walk-law : (n : ℕ) (l : Lanes) (xs : List ℕ) → walk n l xs ≡ lanes n l xs
walk-law (suc n) l {xs} =
    walk-law n {update} xs
walk-law _ _ _ = refl

abbrev start : Lanes
start = record {{ a = checksum-state; b = checksum-state; c = checksum-state; d = checksum-state }}

abbrev pub full-blocks : List ℕ → List ℕ
full-blocks xs =
    let n = length xs in
    to-le 8 (finish n (walk (n / 32) start xs))

pub full-blocks-law : (xs : List ℕ) → full-blocks xs ≡ checksum xs
full-blocks-law xs =
    ap (λ l. to-le 8 (finish (length xs) l)) (walk-law (length xs / 32) start xs)
"""
