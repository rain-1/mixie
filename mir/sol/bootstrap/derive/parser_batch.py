"""Derive a width-batched worker for the structural InstrTable byte parser."""

import re
from pathlib import Path

from definitions import command, project, require

IDENT = r"[\w-]+"
IMPORTS = """from Prim.Native.Nat use ℕ, zero, suc, ◌+◌
from std.List use List, [], ◌∷◌
from std.Path use ◌≡◌, refl, ap, ◌∙◌
"""
TAKE_SHAPE = rf"""
take zero (?P<p>{IDENT}) (?P<xs>{IDENT}) =
ok \(record \{{ value = \[\]; pos = (?P=p); rest = (?P=xs) \}}\)
take \(suc (?P<n1>{IDENT})\) (?P<unused>{IDENT}) \[\] = error (?P<err>{IDENT})
take \(suc (?P<n>{IDENT})\) (?P<cursor>{IDENT}) \((?P<byte>{IDENT}) ∷ (?P<tail>{IDENT})\) =
bind \(take (?P=n) (?P<advance>\([^()]+\)) (?P=tail)\) λ (?P<r>{IDENT})\.
ok \(record \{{ value = (?P=byte) ∷ (?P=r)\.value; pos = (?P=r)\.pos; rest = (?P=r)\.rest \}}\)
"""
REGION_HEAD = rf"""
region (?P<n>{IDENT}) (?P<m>{IDENT}) (?P<p>{IDENT}) (?P<xs>{IDENT}) =
bind \(take (?P=n) (?P=p) (?P=xs)\) λ (?P<part>{IDENT})\.
"""


def equations(source: str, name: str) -> str:
    """Extract the consecutive clauses and their indented continuations."""
    clauses = re.findall(rf"^{name} .*?(?=\n\S|\Z)", source, re.M | re.S)
    return " ".join(" ".join(clauses).split())


def recognize(table: Path, *, direct=False):
    source = (table / "src/Bytes.antt").read_text()
    source = re.sub(r"--[^\n]*", "", source)
    take = re.fullmatch(" ".join(TAKE_SHAPE.split()), equations(source, "take"))
    require(take, "unrecognized structural take clauses or result constructor")
    advance, cursor = take["advance"], re.escape(take["cursor"])
    step = re.fullmatch(rf"\({cursor}\s*\+\s*([1-9][0-9]*)\)", advance)
    require(step or re.fullmatch(rf"\(suc\s+{cursor}\)", advance),
            "take cursor must advance by a positive literal")
    region = re.match(" ".join(REGION_HEAD.split()) + " ", equations(source, "region"))
    require(region, "unrecognized region consumer")
    # Keep the original continuation, including its cursor and all error branches.
    consumer = equations(source, "region")[region.end():]
    errors = re.findall(rf"\berror\s+({IDENT})", consumer)
    failure = take["err"]
    if direct:
        for clause, groups in ((take, ("p", "xs")), (take, ("n1", "unused")),
                               (take, ("n", "cursor", "byte", "tail", "r")),
                               (region, ("n", "m", "p", "xs", "part"))):
            require(len({clause[key] for key in groups}) == len(groups), "aliased parser binders")
        require(len(re.findall(r"^region[ \t]+", source, re.M)) == 1, "extra region clause")
        require(equations(source, "bind") == "bind (error e) f = error e bind (ok a) f = f a",
                "unsupported result bind equations")
        declaration = re.search(r"^pub data Err : Type 0 where\n((?: +[^\n]*\n)+)", source, re.M)
        require(declaration, "missing parser error type")
        for constructor in {failure, *errors}:
            require(re.search(rf"^ +{re.escape(constructor)} *: *Err *$", declaration[1], re.M),
                    "take failure must be a nullary Err constructor")
    return failure, region, consumer, errors, step[1] if step else None


def generate(probe: Path, table: Path, width: int, *, direct=False, reducer=None) -> str:
    """Generate the parser and laws, optionally deriving the cursor from Take."""
    require(type(width) is int and 2 <= width <= 16, "parser batch width must be 2–16")
    require(reducer is None or direct, "custom reducer needs direct recognition")
    failure, region, consumer, errors, step = recognize(table, direct=direct)
    imports = IMPORTS + ("from InstrTable.Bytes use Parser, Result, Parsed, ok, error, "
                         "bind, take, region, " + ", ".join(sorted(set([failure, *errors]))) + "\n")
    heads = [f"b{i}" for i in range(width)]
    args = " ".join(heads)
    prefix = " ∷ ".join(heads)
    n = "(suc " * width + "n" + ")" * width
    if direct:
        # The zero clause preserves the cursor. Each consumed byte applies
        # the same advance once, with left-associated sums in AnTT's printer.
        if reducer is not None:
            require(step is not None, "custom cursor reducer needs a literal step")
            cursor = reducer.cursor(width, int(step))
        elif step is None:
            cursor = "(" + "suc (" * (width - 1) + "suc p" + ")" * width
        else:
            cursor = "(" + "p" + f" + {step}" * width + ")"
    else:
        project(probe, "ParserProbe", table)
        source = probe / "src/Lib.antt"
        source.write_text(imports + f"""
abbrev pub open-prefix : {"ℕ → " * (1 + width)}List ℕ → Result (Parsed (List ℕ))
open-prefix p {args} tail = take {width} p ({prefix} ∷ tail)
""")
        cache = probe / "cache"
        command("antt", "check", source.parent, cache=cache)
        normal = command("antt", "nf", source, "open-prefix", cache=cache).stdout.strip()
        (probe / "normal.txt").write_text(normal + "\n")
        head = f"λ p {args} tail. ok record {{value = {prefix} ∷ []; pos = "
        end = "; rest = tail}"
        require(normal.startswith(head) and normal.endswith(end), "unexpected take normal form")
        cursor = "(" + normal[len(head):-len(end)] + ")"

    parts = [imports, f"""
abbrev TakeResult : Type 0
TakeResult = Result (Parsed (List ℕ))

abbrev prepend : ℕ → TakeResult → TakeResult
prepend b span = bind span λ r. ok (record {{ value = b ∷ r.value; pos = r.pos; rest = r.rest }})

abbrev prepend-block : {"ℕ → " * width}TakeResult → TakeResult
prepend-block {args} (error e) = error e
prepend-block {args} (ok r) =
    ok (record {{ value = {prefix} ∷ r.value; pos = r.pos; rest = r.rest }})
"""]
    steps = "".join(f"prepend {b} (" for b in heads) + "r" + ")" * width
    parts.append(f"""
prepend-law : ({args} : ℕ) (r : TakeResult) →
    prepend-block {args} r ≡ {steps}
prepend-law {args} (error e) = refl
prepend-law {args} (ok r) = refl

abbrev pub batch : ℕ → Parser (List ℕ)
batch {n} p ({prefix} ∷ xs) = prepend-block {args} (batch n {cursor} xs)
batch n p xs = take n p xs

pub batch-law : (n p : ℕ) (xs : List ℕ) → batch n p xs ≡ take n p xs
batch-law {n} p ({prefix} ∷ xs) =
    ap (prepend-block {args}) (batch-law n {cursor} xs)
    ∙ prepend-law {args} (take n {cursor} xs)
batch-law _ _ _ = refl
""")
    m, p, part = (region[k] for k in ("m", "p", "part"))
    parts.append(f"""
abbrev consume : {{A : Type 0}} → Parser A → ℕ → TakeResult → Result (Parsed A)
consume {m} {p} span = bind span λ {part}. {consumer}

abbrev pub packed-region : {{A : Type 0}} → ℕ → Parser A → Parser A
packed-region n m p xs = consume m p (batch n p xs)

pub region-law : {{A : Type 0}} (n : ℕ) (m : Parser A) (p : ℕ) (xs : List ℕ) →
    packed-region n m p xs ≡ region n m p xs
region-law n m p xs = ap (consume m p) (batch-law n p xs)
""")
    return "".join(parts)
