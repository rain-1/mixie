"""Generate proof terms for StageRules. AnTT checks each against the original
MIR and the independent StageCode equation, including the actual signature."""
from backend import term
from frontend import need

IMPORTS = """use Mixer.StageRules as R
use Mixer.StageScalar as U
use Mixer.StageLink as L
from RattleLanguage.Syntax use local_types
use Mixer.StageUpstream as Up
use Mixer.StageCases as Cases
use Mixer.StageSeries as Series
from native.Bool use eqb, leb, ltb
from RattleLanguage.Value use bool
from std.Option use some
from std.Path use ap
from std.Bool use cond as choose
"""

NAMES = ("main", "static", "evaluate", "hits", "apply", "alloc")


def proof(body, regs, stack=(), depth=0):
    # Carry expression names for register values. R.Reads obligations
    # reduce by refl only if the corresponding real MIR locals agree.
    def val(a):
        if a[0] == "copy":
            return regs[a[1]]
        need(a[:2] == ("constant", ("int", "u64")), f"unsupported operand {a}")
        return f"(U.literal {a[2]} omega)"

    if body == "skip":
        need(stack, "evaluator path falls through without returning")
        # Pop the current block, keeping enclosing continuations explicit.
        k = "R.end"
        for rest in reversed(stack[1:]):
            k = f"(R.more types {term(rest)} {k})"
        return f"(R.pop {{k = {k}}} {{r = {term(stack[0])}}} " + proof(stack[0], regs, stack[1:], depth) + ")"
    _, stmt, tail = body
    state = regs.copy()
    new = f"w{depth}"
    match stmt:
        case ("return", a):
            return f"(R.finish {val(a)} refl)"
        case ("assign", d, ("operand", a)):
            state[d] = val(a)
            step = f"R.move {val(a)} refl refl"
        case ("assign", d, ("load", place)):
            state[d] = new
            step = f"R.fetch {val(place[2])}.0 refl refl refl omega λ {new}."
        case ("store", place, v):
            step = f"R.write {val(place[2])}.0 {val(v)} refl refl refl omega"
        case ("call", d, _, [_, a, b]):
            state[d] = new
            step = f"R.invoke {val(a)} {val(b)} refl refl refl refl omega λ {new}."
        case ("cond", a, left, right):
            arms = [proof(p, regs, (tail, *stack), depth + 1) for p in (left, right)]
            return f"(R.dispatch {val(a)} refl\n{arms[0]}\n{arms[1]})"
        case ("assign", d, ("binary", op, _, a, b)):
            x, y = val(a), val(b)
            check = "refl"
            if op in ("eq", "ne", "le", "lt"):
                pred, rule = {"eq": ("eqb", "equal"), "ne": ("eqb", "different"),
                              "le": ("leb", "below"), "lt": ("ltb", "less")}[op]
                test = f"({pred} {x}.0 {y}.0)"
                state[d] = f"(choose {test} 0 1)" if op == "ne" else f"(B.bit {test})"
                switch = "no" if op == "ne" else "yes"
                check = f"(U.{rule} {x}.0 {y}.0 ∙ ap (λ z. some (bool z)) (R.{switch} {test}))"
                step = f"R.test {x} {y} {state[d]} refl refl refl {check} refl"
            else:
                if op == "bit_and":
                    bits = int(b[2]).bit_length()
                    need(bits in (4, 8, 16, 32) and int(b[2]) == 2**bits - 1, "unsupported mask")
                    state[d] = f"(U.low{bits} {x})"
                    check = f"(U.mask{bits} {x}.0 {x}.1)"
                elif op == ("shr", "wrapping"):
                    state[d] = f"(U.shr{b[2]} {x})"
                elif op == ("sub", "wrapping"):
                    state[d] = f"(U.pred {x})"
                    check = f"(U.minus {x}.0)"
                else:
                    fn, rule = {"mul": ("product", "times"), "add": ("sum", "plus")}[op[0]]
                    state[d] = f"(U.{fn} {x} {y})"
                    check = f"(U.{rule} {x}.0 {y}.0)"
                step = f"R.math {x} {y} {state[d]} refl refl refl {check} refl"
        case _:
            raise ValueError(stmt)
    return f"({step}\n{proof(tail, state, stack, depth + 1)})"


def entry(i, count, body):
    name = NAMES[i]
    p = proof(body, {"1": "x", "2": "y"}).replace("\n", "\n    ")
    return f"""
pub run-{name} : L.Entry output (λ _. C.{name}) {i}
run-{name} a b ha hb =
    let x = U.literal a ha in
    let y = U.literal b hb in
    let types = local_types (make {count} skip) in
    R.begin {{fs = output}} {{j = {i}}} (make {count} {term(body)}) a b {{e = C.{name} a b}} refl refl refl refl refl refl ha hb
    {p}
"""


def certificate(program, table):
    need(len(table) == len(NAMES), "expected the six Mixie functions")
    entries = "".join(entry(i, n, body)
                      for i, ((n, _), body) in enumerate(zip(program, table, strict=True)))
    return entries + """
pub linked : L.All output table
linked = L.bundle output table matches run-main run-static run-evaluate run-hits run-apply run-alloc

pub sound : Up.Sound output
sound = Up.sound output table matches linked

pub projections-upstream : Series.Projections output
projections-upstream = Series.series output table matches linked

pub matching : Cases.Matches output
matching = Cases.matches output table matches linked

pub tested : Cases.Examples output
tested = Cases.examples output matching

pub exhaustion : Cases.Exhaustion output
exhaustion = Cases.exhaust output table matches linked

pub boundary : Cases.Boundary output
boundary = Cases.boundary output table matches linked
"""


BOOT = """
pub upstream : Up.Build output
upstream = Up.boot output table matches linked completed
"""
