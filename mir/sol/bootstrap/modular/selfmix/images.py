"""Read AnTT constructor normal forms and print the final arithmetic subset."""
import re

TAGS = set("""invalid st dyn lit walk loop lift branch defer call later pack left right
              same add mul pred index inc""".split())


def parse(text):
    """Tree ::= cell Atom Atom | num Nat | tag. Never accept partial output."""
    tokens = (word.removeprefix("SelfMix.Machine.") for word in re.findall(r"[()]|[^\s()]+", text))

    def atom():
        token = next(tokens, None)
        if token == "(":
            result = tree()
            if next(tokens, None) != ")":
                raise ValueError("unbalanced image")
            return result
        if token in TAGS:
            return token
        raise ValueError(f"unrecognized or failed reduction: {token}")

    def tree():
        token = next(tokens, None)
        if token == "cell":
            return atom(), atom()
        if token == "num":
            literal = next(tokens, "")
            if re.fullmatch(r"0|[1-9][0-9]*", literal):
                return int(literal)
        if token in TAGS:
            return token
        raise ValueError(f"invalid tree: {token}")

    result = tree()
    if next(tokens, None) is not None:
        raise ValueError("trailing image data")
    return result


def syntax(t):
    def atom(x):
        return x if isinstance(x, str) else f"({syntax(x)})"
    match t:
        case (a, b):
            return f"cell {atom(a)} {atom(b)}"
        case int(n):
            return f"num {n}"
        case _:
            return t


def check_program(tree):
    """A closed residual program has no free static input or staging forms."""
    match tree:
        case "dyn" | ("lit", _):
            return
        case ("loop", body):
            check_program(body)
        case ("call" | "branch", (c, (a, b))):
            for term in (c, a, b):
                check_program(term)
        case _:
            raise ValueError("unresolved staging or malformed output")


def module(definitions):
    imports = {"Tree"}
    lines = []
    for name, tree in definitions.items():
        check_program(tree)
        body = syntax(tree)
        imports.update(re.findall("[a-z]+", body))
        lines.append(f"abbrev pub {name} : Tree\n{name} = {body}\n")
    return ("-- Generated AnTT constructor data. No dependency on Mix.\n"
            f"from SelfMix.Machine use {', '.join(sorted(imports))}\n\n" + "\n".join(lines))


def arithmetic(tree, names=None):
    """Print the emitted AST. Do not unfold source functions or compute operands."""
    def emit(term, precedence=0):
        match term:
            case "dyn" if names is None:
                return "p"
            case ("lit", int(n)):
                return str(n)
            case ("call", (("lit", "index"), (("lit", int(i)), "dyn"))) if (
                    names is not None and 0 <= i < len(names)):
                return names[i]
            case ("call", (("lit", "add"), (a, b))):
                expr = f"{emit(a, 1)} + {emit(b, 2)}"
                return f"({expr})" if precedence > 1 else expr
            case ("call", (("lit", "mul"), (a, b))):
                return f"{emit(a, 2)} * ({emit(b)})"
            case _:
                raise ValueError("unexpected arithmetic or out-of-range byte access")

    return emit(tree)
