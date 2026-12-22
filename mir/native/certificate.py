"""Reify the file as literal u64s. Only AnTT can establish AreComputed."""
import re
import struct

from project import BOOT, RATTLE


def unfoldings():
    # Upstream seals several calculations. Request transparency locally
    # only in the equalities that recompute the actual linker pieces.
    names = ["native.List.replicate"]
    roots = {"RattleMini": BOOT / "backend/src",
             "RattleCallTable": RATTLE / "build/call-table/src"}
    for crate in ("assembler", "object", "base", "link", "x64_refinement"):
        roots["Rattle." + crate] = RATTLE / "build/mounts" / crate / "src"
    for prefix, root in roots.items():
        for path in sorted(root.rglob("*.antt")):
            if "Lemmas" in path.parts:
                continue
            module = ".".join([prefix, *path.relative_to(root).with_suffix("").parts])
            for name in re.findall(r"(?m)^\s*unfoldable pub (\S+) :", path.read_text()):
                names.append(f"{module}.{name}")
    # Members of 'unfoldable mutual' groups in the backend.
    names.extend("RattleMini.Control." + n for n in ("run_statement", "run_body", "run_arms"))
    names.extend("RattleMini.X64." + n for n in ("into", "based", "compared"))
    return "unfolding " + " ".join(names)


def transparent_hints(src):
    # Survey.at and Survey.callee are opaque. Use record literals for
    # these *hints*. The backend theorem checks arbitrary hint tables.
    for path in src.glob("Entries*.antt"):
        text = path.read_text().replace("use at, callee, first_need", "use first_need")
        path.write_text(text.replace("abbrev pub value : Entries", """from RattleMini.Linker.Directory use Entry
from RattleMini.Item use Item
from RattleLanguage.Value use Callee
abbrev at : Item → ℕ → Entry
at item offset = record { item = item; offset = offset }
abbrev callee : ℕ → C.GenericArgs → Callee
callee id arguments = record { id = id; generic_args = C.from_args arguments }
abbrev pub value : Entries"""))


def partition(folder, image):
    # The survey supplies boundaries only. Read every word from the ELF.
    offset = 0
    pieces = []
    for i in range(int((folder / "Count").read_text())):
        size = (folder / f"Piece{i}").read_text().count("∷")
        pieces.append(struct.unpack_from(f"<{size}Q", image, offset))
        offset += 8 * size
    if offset != len(image):
        raise ValueError("the piece boundaries do not cover the whole file")
    return pieces


HEADER = """from Build.Layout use value as hints
from Build.Statics use value as ids
from Build.Whole use value as source
from Build.Compiled use compiled
from Prim.Native.Nat use ℕ, zero, suc, ◌<◌
from Rattle.link.specs.Loading use file_of
from Rattle.linux.specs.Executable use IsCompiledFrom
from RattleMini.Linker use piece_count, jobs
from RattleMini.Program use piece, program_of, usual_config
from RattleMiniProof.Link.Claim use file_from
from RattleMiniProof.Theorem use AreComputed
from native.List use get_or, length
from std.Option use some
from std.List use List, [], ◌∷◌
from std.Path use refl, ◌≡◌
"""


def check_word_list(i, words, opens):
    value = " ∷ ".join([*map(str, words), "[]"])
    return f"""
abbrev pub p{i} : List ℕ
p{i} = {value}
pub check{i} : piece source ids hints {i} ≡ some p{i}
{opens}
check{i} = refl
"""


def certificate(pieces):
    opens = unfoldings()
    checks = "".join(check_word_list(i, w, opens) for i, w in enumerate(pieces))
    value = " ∷ ".join([*(f"p{i}" for i in range(len(pieces))), "[]"])
    cases = []
    for i in range(len(pieces) + 1):
        last = i == len(pieces)
        pattern = "(suc " * i + ("n" if last else "zero") + ")" * i
        cases.append(f"each {pattern} " + ("bad = absurd omega" if last else f"_ = check{i}"))
    return HEADER + checks + f"""
abbrev pub pieces : List (List ℕ)
pieces = {value}

pub count : length pieces ≡ piece_count hints
unfolding piece_count jobs
count = refl

pub each : (i : ℕ) → i < length pieces → piece source ids hints i ≡ some (get_or pieces i [])
{chr(10).join(cases)}

pub computed : AreComputed source ids hints pieces
computed = record {{ count = count; each = each }}

abbrev pub image : List ℕ
image = file_from pieces

pub executable : IsCompiledFrom usual_config (program_of source ids) source.main (file_of image)
executable = compiled pieces computed
"""
