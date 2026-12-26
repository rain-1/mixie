"""Generate a fixed-offset loop for a bounded class of checksum definitions."""

import re
from pathlib import Path

from definitions import command, prefix, project, require


NAME = r"[a-zA-Z][a-zA-Z0-9-]*"


def body(source, name, args):
    match = re.search(rf"^{name} {args} =\s*(.*(?:\n[ \t]+.*)*)", source, re.M)
    require(match, f"missing equation for {name} {args}")
    return " ".join(match[1].split())


def clauses(source, name, count):
    """The direct reducer has no pattern-match compiler for extra cases."""
    found = re.findall(rf"^{re.escape(name)}[ \t]+", source, re.M)
    require(len(found) == count, f"unexpected number of clauses for {name}")


def direct_reads(table, reads, names, reducer=None):
    bytes_source = (table / "src/Bytes.antt").read_text()
    clauses(bytes_source, "value-le", 2)
    cons = re.fullmatch(r"b \+ (\d{1,3}) \* value-le bs",
                        body(bytes_source, "value-le", r"\(b ∷ bs\)"))
    require(body(bytes_source, "value-le", r"\[\]") == "0"
            and cons and int(cons[1]) >= 2,
            "unsupported value-le equations")
    radix = int(cons[1])
    if reducer is not None:
        return {key: reducer.word(names[:-1], start, width, radix)
                for key, (_, start, width) in reads.items()}
    normal = {}
    for key, (_, start, width) in reads.items():
        window = names[start:start + width]
        # The normalizer folds the innermost multiplication by zero.
        expr = f"{window[-1]} + 0"
        for byte in reversed(window[:-1]):
            expr = f"{byte} + {radix} * ({expr})"
        normal[key] = expr
    return normal


def normalize_reads(probe, table, stride, reads, names, pattern):
    args = " ".join(names)
    signature = "ℕ → " * stride + "List ℕ → ℕ"
    project(probe, "OffsetProbe", table)
    module = probe / "src/Lib.antt"
    words = ", ".join(sorted({word for word, _ in reads}))
    module.write_text(f"""from Prim.Native.Nat use ℕ, ◌+◌, ◌*◌
from std.List use List, ◌∷◌
from InstrTable.Checksum use {words}
""" + "".join(
        f"abbrev pub {query} : {signature}\n{query} {args} = {word} {index} {pattern}\n"
        for (word, index), (query, _, _) in reads.items()
    ))
    cache = probe / "cache"
    command("antt", "check", module.parent, cache=cache)
    normal = {}
    for key, (query, _, _) in reads.items():
        term = command("antt", "nf", module, query, cache=cache).stdout.strip()
        header = f"λ {args}. "
        expr = term.removeprefix(header)
        require(term.startswith(header) and re.fullmatch(r"[b0-9+*() ]+", expr)
                and set(re.findall(r"b\d+", expr)) <= set(names[:-1]),
                f"unsupported normal form: {term}")
        normal[key] = expr
    return normal


def generate(probe: Path, table: Path, *, direct: bool = False, reducer=None) -> str:
    """Extract the loop and wrapper, with optional direct word-read derivation."""
    require(reducer is None or direct, "custom reducer needs direct recognition")
    source = (table / "src/Checksum.antt").read_text()
    recur = re.search(
        rf"^lanes \(suc (\w+)\) (\w+) (\w+) = "
        rf"lanes \1 \(({NAME}) \2 \3\) \(({NAME}) (\d{{1,3}}) \3\)$",
        source, re.M,
    )
    require(recur, "unsupported recursive lanes equation")
    _, state, data, block, drop, stride_text = recur.groups()
    if direct:
        require(len(set(recur.groups()[:3])) == 3, "aliased lane arguments")
        clauses(source, "lanes", 2)
        clauses(source, "checksum", 1)
        clauses(source, block, 1)
        clauses(source, drop, 3)
    stride = int(stride_text)
    require(1 <= stride <= 64, "stride outside the specialization bound")
    require(body(source, "lanes", f"zero {state} {data}") == f"{block} {state} {data}",
            "unsupported final block equation")
    require(
        body(source, drop, "zero xs") == "xs"
        and body(source, drop, r"\(suc n\) \[\]") == "[]"
        and body(source, drop, r"\(suc n\) \(x ∷ xs\)") == f"{drop} n xs",
        "unsupported advancing function",
    )
    match = re.fullmatch(r"record \{ (.*) \}", body(source, block, f"{state} {data}"))
    require(match, "expected a record update")
    fields = []
    assignments = match[1].split(";")
    require(1 <= len(assignments) <= 16, "lane count outside the specialization bound")
    for assignment in assignments:
        lane = re.fullmatch(
            rf"({NAME}) = ({NAME}) {state}\.\1 \(({NAME}) (\d{{1,3}}) {data}\)",
            assignment.strip(),
        )
        require(lane, "expected a lane update using a literal word index")
        fields.append((*lane.groups()[:3], int(lane[4])))
    require(len({field for field, _, _, _ in fields}) == len(fields), "duplicate lane")
    reads = {}
    for _, _, word, index in fields:
        match = re.fullmatch(
            rf"value-le \(({NAME}) (\d{{1,3}}) \({drop} \((\d{{1,3}}) \* i\) xs\)\)",
            body(source, word, "i xs"),
        )
        require(match, f"unsupported read definition for {word}")
        take, width_text, spacing_text = match.groups()
        width, spacing = int(width_text), int(spacing_text)
        if direct:
            clauses(source, word, 1)
            clauses(source, take, 3)
            require(
                body(source, take, "zero xs") == "[]"
                and body(source, take, r"\(suc n\) \[\]") == "[]"
                and body(source, take, r"\(suc n\) \(x ∷ xs\)") == f"x ∷ {take} n xs",
                "unsupported take function",
            )
        require(width > 0 and spacing > 0 and spacing * index + width <= stride,
                f"{word} {index} extends beyond the block")
        reads.setdefault((word, index), (f"read-{len(reads)}", spacing * index, width))

    wrapper = re.fullmatch(
        rf"let (\w+) = length (\w+) in to-le (\d{{1,3}}) \(({NAME}) "
        rf"\1 \(lanes \(\1 / (\d{{1,3}})\) \((record \{{ .* \}})\) \2\)\)",
        body(source, "checksum", r"\w+"),
    )
    require(wrapper and int(wrapper[5]) == stride, "unsupported checksum wrapper")
    length, stream, width, finish, _, seed = wrapper.groups()
    if direct:
        require(length != stream and re.search(rf"^checksum {stream} =", source, re.M),
                "checksum input or length shadowed")
    seed_fields = set(re.findall(rf"= ({NAME})(?=\s*[;}}])", seed))

    names, pattern = prefix(stride, True)
    normal = (direct_reads(table, reads, names, reducer) if direct else
              normalize_reads(probe, table, stride, reads, names, pattern))
    record = ";\n        ".join(
        f"{field} = {mix} l.{field} ({normal[word, index]})"
        for field, mix, word, index in fields
    )
    imports = ", ".join(sorted({"Lanes", "lanes", "checksum", finish, *seed_fields,
                                *(mix for _, mix, _, _ in fields)}))
    update = f"(record {{ {record} }})"
    return f"""from Prim.Native.Nat use ℕ, suc, ◌+◌, ◌*◌, ◌/◌
from std.List use List, ◌∷◌
from std.Path use ◌≡◌, refl, ap
from InstrTable.Bytes use to-le, length
from InstrTable.Checksum use {imports}

abbrev pub walk : ℕ → Lanes → List ℕ → Lanes
walk (suc n) l {pattern} = walk n {update} rest
walk n l xs = lanes n l xs

pub walk-law : (n : ℕ) (l : Lanes) (xs : List ℕ) → walk n l xs ≡ lanes n l xs
walk-law (suc n) l {pattern} = walk-law n {update} rest
walk-law _ _ _ = refl

abbrev start : Lanes
start = {seed}

abbrev pub full-blocks : List ℕ → List ℕ
full-blocks {stream} =
    let {length} = length {stream} in
    to-le {width} ({finish} {length} (walk ({length} / {stride}) start {stream}))

pub full-blocks-law : (xs : List ℕ) → full-blocks xs ≡ checksum xs
full-blocks-law xs =
    ap (λ l. to-le {width} ({finish} (length xs) l)) (walk-law (length xs / {stride}) start xs)
"""
