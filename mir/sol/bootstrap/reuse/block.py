"""Generate a bounded number of recursive steps and the corresponding inductions."""
from definitions import HERE, TABLE, project, command, require

HEADER = """from Prim.Native.Nat use ℕ, suc
from std.List use List, [], ◌∷◌, ◌++◌
from std.Path use ◌≡◌, refl
"""


def nest(head, count, last):
    return (f"({head} " * count) + last + ")" * count


def normalize_take(probe, n, names):
    """Run the original parser on an open prefix, including a dynamic cursor and tail."""
    project(probe, "OpenTake", TABLE)
    source = probe / "src/Lib.antt"
    args = " ".join(names)
    source.write_text(f"""from Prim.Native.Nat use ℕ, ◌+◌
from std.List use List, [], ◌∷◌
from InstrTable.Bytes use take, ok, Result, Parsed

abbrev pub unpack : {"ℕ → " * (1+n)}List ℕ → Result (Parsed (List ℕ))
unpack p {args} rest = take {n} p ({" ∷ ".join(names)} ∷ rest)
""")
    nf = command("antt", "nf", source, "unpack", cache=probe/"cache").stdout.strip()
    (probe / "normal.txt").write_text(nf + "\n")
    header = f"λ p {args} rest. ok record {{value = "
    end = "; rest = rest}"
    require(nf.startswith(header) and nf.endswith(end), "unknown take normal form")
    value, cursor = nf[len(header):-len(end)].split("; pos = ")
    require(value.endswith(" ∷ []") and cursor.startswith("p + "), "nonlinear take")
    return value.removesuffix(" ∷ []"), "(" + cursor + ")"


def generate(kind, n, probe):
    require(2 <= n <= 16, "batch limit")
    xs = [f"b{i}" for i in range(n)]
    names = " ".join(xs)
    cons = " ∷ ".join(xs)
    pat = f"({cons} ∷ xs)"
    prefix = nest("suc", n, "n")
    if kind == "Take":
        value, cursor = normalize_take(probe, n, xs)
        nested = "".join(f"cons {x} (" for x in xs) + "r" + ")" * n
        template = (HERE / "Take.antt.in").read_text()
        return (template.replace("@args", names).replace("@list", cons)
                .replace("@types", "ℕ → " * n).replace("@steps", nested)
                .replace("@value", value).replace("@n", prefix).replace("@p", cursor))
    if kind == "Join":
        return HEADER + f"""
abbrev pub join : List ℕ → List ℕ → List ℕ
join {pat} ys = {cons} ∷ join xs ys
join xs ys = xs ++ ys

pub join-law : (xs ys : List ℕ) → join xs ys ≡ xs ++ ys
join-law {pat} ys = λ i. {cons} ∷ join-law xs ys i
join-law _ _ = refl
"""
    if kind == "Size":
        return HEADER + f"""from InstrTable.Bytes use length

abbrev pub countFast : List ℕ → ℕ
countFast {pat} = {nest("suc", n, "(countFast xs)")}
countFast xs = length xs

pub countFast-law : (xs : List ℕ) → countFast xs ≡ length xs
countFast-law {pat} = λ i. {nest("suc", n, "(countFast-law xs i)")}
countFast-law _ = refl
"""
    if kind == "Front":
        text = HEADER + "from InstrTable.Checksum use take-front, drop-front\n"
        for name, old, wrap in (("prefix", "take-front", cons + " ∷ "), ("skip", "drop-front", "")):
            text += f"""
abbrev pub {name} : ℕ → List ℕ → List ℕ
{name} {prefix} {pat} = {wrap}{name} n xs
{name} n xs = {old} n xs

pub {name}-law : (n : ℕ) (xs : List ℕ) → {name} n xs ≡ {old} n xs
{name}-law {prefix} {pat} = λ i. {wrap}{name}-law n xs i
{name}-law _ _ = refl
"""
        return text
    raise ValueError(kind)
