"""Lift the installed projection entry, refusing any unmodeled live instruction."""


def copy(operand):
    if operand.kind != "Copy":
        raise ValueError("expected register operand")
    return operand.fields[0]


def lift(ins):
    op, *args = ins
    if op == "Assign":
        dst, expr = args
        if expr.kind == "Binary":
            test, ty, lhs, rhs = expr.fields
            if (test.kind == "Eq" and ty.kind == "Int" and ty.fields[0].kind == "U64"
                    and copy(lhs) == 0 and rhs.kind == "Constant"):
                return "test-tag", dst, rhs.fields[1]
        if expr.kind == "Operand":
            literal, = expr.fields
            if literal.kind == "Constant" and literal.fields[0].kind == "Bool":
                return "literal-tag", dst, literal.fields[1]
        if expr.kind == "Extract":
            base, tag, field = expr.fields
            if tag == 0 and field in (0, 1):
                return "field", dst, copy(base), field
        if expr.kind == "Construct":
            ty, tag, values = expr.fields
            if ty.kind == "Term" and tag == 0 and len(values) == 2:
                return "pair", dst, *map(copy, values)
    if op == "branch":
        selector, cases, default = args
        if cases.keys() == {1}:
            return "jump-if-one", copy(selector), cases[1], default[0]
    if op == "goto":
        return "goto", args[0][0]
    if op == "Call":
        dst, callee, inputs = args
        if callee.kind == "Function" and not callee.fields[1] and len(inputs) == 4:
            return "invoke", dst, callee.fields[0], *map(copy, inputs)
    if op == "Return":
        return "finish", copy(args[0])
    raise ValueError(f"unmodeled projection entry instruction {ins}")


def instructions(code, live):
    return "[ " + ", ".join(" ".join(map(str, lift(ins))) if pc in live else "unavailable"
                            for pc, ins in enumerate(code)) + " ]"


def instance(name, source, target, ident, live, tag):
    # The source and installed images are lifted independently. Masking
    # dead slots with traps makes an incorrect live set fail the call claim.
    original = instructions(source.code[ident], live)
    installed = instructions(target.code[ident], live)
    symbol = {4: "projection::bind", 2: "template::compile"}[tag]
    callee, = [k for k, f in source.table.functions.items() if f.name == symbol]
    cost = len(live) - 1
    return f"""
abbrev {name}-original : List Instruction
{name}-original = {original}
abbrev {name}-installed : List Instruction
{name}-installed = {installed}

abbrev {name}-before : Slice → Slice → Slice → Slice → Dispatch
{name}-before a b c d = walk {name}-original (length {name}-original) 0 0 (initial {tag} a b c d)
abbrev {name}-after : Slice → Slice → Slice → Slice → Dispatch
{name}-after a b c d = walk {name}-installed (length {name}-installed) 0 0 (initial {tag} a b c d)

pub {name}-source-call : (a b c d : Slice) →
    {name}-before a b c d ≡ tail {cost} {callee} a b c d
{name}-source-call a b c d = refl
pub {name}-target-call : (a b c d : Slice) →
    {name}-after a b c d ≡ tail {cost} {callee} a b c d
{name}-target-call a b c d = refl

pub {name}-execution : (Heap : Type 0) (calls : Callees Heap) (fuel : ℕ) (h : Heap)
    (a b c d : Slice) →
    apply calls fuel h ({name}-after a b c d) ≡ apply calls fuel h ({name}-before a b c d)
{name}-execution Heap calls fuel h a b c d =
    ap (apply calls fuel h) ({name}-target-call a b c d ∙ sym ({name}-source-call a b c d))
"""
