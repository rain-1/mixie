"""Generate bounded list-fold batches and their AnTT equality proofs."""

import argparse
from pathlib import Path
import re
import sys


IDENT = r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*"
TOKEN = re.compile(rf"{IDENT}|[0-9]+|[()+*]")
MAX_WIDTH = 16
MAX_EXPRESSION = 512


def expression(rhs, head=None, name=None, tail=None):
    """Recognize the grammar and mark the head and recursive call as holes."""
    if len(rhs) > MAX_EXPRESSION or TOKEN.sub("", rhs).strip():
        return None
    tokens = TOKEN.findall(rhs)
    index = 0

    def term():
        nonlocal index
        if index == len(tokens):
            raise ValueError
        token = tokens[index]
        index += 1
        if token == "(":
            result = ["(", *infix(), ")"]
            if index == len(tokens) or tokens[index] != ")":
                raise ValueError
            index += 1
            return result
        if token == "suc":
            return [token, *term()]
        if token == name and index < len(tokens) and tokens[index] == tail:
            index += 1
            return ["@rec"]
        if token == head:
            return ["@head"]
        if token == "zero" or token.isdecimal():
            return [token]
        raise ValueError

    def infix():
        nonlocal index
        result = term()
        while index < len(tokens) and tokens[index] in {"+", "*"}:
            operator = tokens[index]
            index += 1
            result.extend([operator, *term()])
        return result

    try:
        result = infix()
    except ValueError:
        return None
    return result if index == len(tokens) else None


def derive(source: str, name: str, width: int) -> str | None:
    """Return a transformed module or None outside the supported grammar."""
    if type(width) is not int or not 2 <= width <= MAX_WIDTH:
        return None
    if not re.fullmatch(IDENT, name) or name in {"suc", "zero"}:
        return None
    # Leave existing comments and layout untouched in the returned module.
    clean = re.sub(r"[ \t]+--[^\n]*|^--[^\n]*", "", source, flags=re.MULTILINE)
    lines = [line.rstrip() for line in clean.splitlines() if line.strip()]
    declarations = [i for i, line in enumerate(lines) if re.match(rf"{name}\s", line)]
    signatures = [
        i for i, line in enumerate(lines)
        if re.fullmatch(rf"abbrev (?:pub )?{name}\s*:\s*List\s+ℕ\s*→\s*ℕ", line)
    ]
    if len(signatures) != 1:
        return None
    start = signatures[0]
    if declarations != [start + 1, start + 2]:
        return None
    if start + 3 < len(lines) and lines[start + 3][0].isspace():
        return None
    base = re.fullmatch(rf"{name}\s+\[\]\s*=\s*(.+)", lines[start + 1])
    step = re.fullmatch(
        rf"{name}\s+\(({IDENT})\s+∷\s+({IDENT})\)\s*=\s*(.+)", lines[start + 2]
    )
    if base is None or step is None or expression(base[1]) is None:
        return None
    head, tail, rhs = step.groups()
    if len({head, tail, name, "suc", "zero"}) != 5:
        return None
    tokens = expression(rhs, head, name, tail)
    if tokens is None or tokens.count("@rec") != 1:
        return None

    batch = f"{name}-batch"
    law = f"{batch}-law"
    if re.search(rf"(?<![\w-])(?:{batch}|{law})(?![\w-])", clean):
        return None
    prefix = "fold-generated"
    if prefix in clean:
        prefix = f"{prefix}-{len(clean)}"
        while prefix in clean:
            prefix += "-x"
    heads = [f"{prefix}-head-{i}" for i in range(width)]
    rest = f"{prefix}-tail"
    result = f"{prefix}-result"
    pattern = "(" + " ∷ ".join([*heads, rest]) + ")"

    def unroll(value):
        for item in reversed(heads):
            substitutions = {"@head": item, "@rec": f"({value})"}
            value = " ".join(substitutions.get(token, token) for token in tokens)
        return value

    # AnTT imports must precede declarations.
    path_import = "from std.Path use ◌≡◌, refl, ap"
    if path_import not in clean.splitlines():
        # Reuse an existing import if it supplies all three names.
        imports = [line.split(" use ", 1)[1] for line in lines
                   if line.startswith("from std.Path use ")]
        available = {item.strip() for line in imports for item in line.split(",")}
        needed = [item for item in ("◌≡◌", "refl", "ap") if item not in available]
        if needed:
            source = "from std.Path use " + ", ".join(needed) + "\n" + source
    return source.rstrip() + f"""

abbrev pub {batch} : List ℕ → ℕ
{batch} {pattern} = {unroll(f"{batch} {rest}")}
{batch} {rest} = {name} {rest}

pub {law} : ({rest} : List ℕ) → {batch} {rest} ≡ {name} {rest}
{law} {pattern} =
    ap (λ {result}. {unroll(result)}) ({law} {rest})
{law} _ = refl
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("name")
    parser.add_argument("width", type=int)
    args = parser.parse_args()
    source = args.input.read_bytes().decode("utf-8")
    transformed = derive(source, args.name, args.width)
    if transformed is None:
        print("unsupported fold, passing source through", file=sys.stderr)
    sys.stdout.write(source if transformed is None else transformed)


if __name__ == "__main__":
    main()
