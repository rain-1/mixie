#!/usr/bin/env python3
"""Negative controls run by real AnTT. Every refusal is paired with a positive.

Claims   a false statement must be refused by `antt check` with TypeMismatch,
         while its true twin is admitted and replayed by both kernels.
Witness  a tampered result, memory, trace or budget of a real producer run is
         refused, while the untampered one is admitted.
Table    a tampered function fails the static check of `Pinned`.
Mutants  a deliberately wrong semantics is refused by a named theorem or by a
         true behaviour statement.
Core     tampered core text is refused by `antt-core` in both kernels.

    python3 -B controls.py [--work DIR]
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import differential
import edges
from differential import antt, antt_core, audited, listing, module_text, lemmas, witness
from project import make_project, copy_package, HERE

REFUSAL = re.compile(r"^src/(\w+)\.antt:\d+:\d+: (\w+): in `([^`]+)`", re.M)
MAX = 2 ** 64 - 1


def fail(message, output=""):
    sys.exit(output[-6000:] + "\nFAIL " + message)


def summary_of(build):
    lines = [l for l in build.stdout.splitlines() if "checked together" in l]
    return lines[-1] if lines else ""


def accepted(build):
    return build.returncode == 0 and " 0 not," in summary_of(build)


def replayed(cache, names):
    report = antt_core(cache, names)
    if not audited(report, len(names)):
        fail("antt-core replay of the positive twins", report.stdout)


def refuted(build, expected):
    """`antt` refused exactly the expected declarations, each as a TypeMismatch."""
    seen = {(m, name): kind for m, kind, name in REFUSAL.findall(build.stdout)
            if kind != "DependsOnUnadmitted"}
    if build.returncode != 1 or set(seen) != set(expected) or set(seen.values()) != {"TypeMismatch"}:
        missing = sorted(set(expected) - set(seen))
        extra = sorted((k, v) for k, v in seen.items() if k not in set(expected) or v != "TypeMismatch")
        fail(f"controls were not refused as expected; missing {missing}; unexpected {extra}",
             build.stdout)


# ------------------------------------------------------------- claim twins

PRELUDE = """from MirSem.Value use Value, k-u32, k-u64, k-usize, k-i32, v-unit, v-bool, v-int
from MirSem.Fault use Res, done, fail, trap, refuse, overflow, divide-by-zero, signed-range, unknown-operation, ill-typed, lossy-cast
from MirSem.Arith use binary, complement, cast-word, strict, wrapping, op-add, op-sub, op-mul, op-div, op-eq, op-ne, op-lt, op-le, op-gt, op-ge, s-bool, s-int
from MirSem.Syntax use decode, rvalue, Rvalue, r-not
from Prim.Native.Nat use ℕ
from InstrTable.Wire use con, num, seq, nnil, ncons
from std.Option use Option, none, some
from std.Bool use true, false
from std.Path use ◌≡◌, refl
"""


def word(kind, n):
    return f"(v-int k-{kind} {n})"


def binary(op, scalar, x, y):
    return f"binary {{P = ℕ}} {op} {scalar} {x} {y}"


def ok(kind, n):
    return f"done {word(kind, n)}"


def answer(b):
    return f"done (v-bool {'true' if b else 'false'})"


TRAP, ZERO = "fail (trap overflow)", "fail (trap divide-by-zero)"
UNKNOWN, TYPED = "fail (refuse unknown-operation)", "fail (refuse ill-typed)"


def facts():
    """(category, name, left-hand side, true right-hand side, false one)."""
    rows = []

    def op(category, name, operator, kind, a, b, truth, lie):
        rows.append((category, name, binary(operator, f"(s-int k-{kind})", word(kind, a), word(kind, b)),
                     truth, lie))

    for kind, top in (("u32", 2 ** 32 - 1), ("u64", MAX), ("usize", MAX)):
        op("wrap-overflow", f"add-strict-{kind}", "(op-add strict)", kind, top, 1, TRAP, ok(kind, 0))
        op("wrap-overflow", f"add-wrapping-{kind}", "(op-add wrapping)", kind, top, 1, ok(kind, 0), TRAP)
        op("wrap-overflow", f"add-edge-{kind}", "(op-add strict)", kind, top - 1, 1, ok(kind, top), TRAP)
        op("wrap-overflow", f"sub-strict-{kind}", "(op-sub strict)", kind, 0, 1, TRAP, ok(kind, 0))
        op("wrap-overflow", f"sub-wrapping-{kind}", "(op-sub wrapping)", kind, 0, 1, ok(kind, top), ok(kind, 0))
        op("wrap-overflow", f"mul-strict-{kind}", "(op-mul strict)", kind, top, 2, TRAP, ok(kind, top - 1))
        op("wrap-overflow", f"mul-wrapping-{kind}", "(op-mul wrapping)", kind, top, 2, ok(kind, top - 1), TRAP)
        op("wrap-overflow", f"div-zero-{kind}", "(op-div strict)", kind, 1, 0, ZERO, ok(kind, 0))
        op("wrap-overflow", f"div-floor-{kind}", "(op-div strict)", kind, 7, 2, ok(kind, 3), ok(kind, 4))
        op("comparison", f"lt-max-{kind}", "op-lt", kind, top, 0, answer(False), answer(True))
        op("comparison", f"le-equal-{kind}", "op-le", kind, top, top, answer(True), answer(False))
        op("comparison", f"gt-max-{kind}", "op-gt", kind, top, 0, answer(True), answer(False))
        op("comparison", f"ge-less-{kind}", "op-ge", kind, 0, 1, answer(False), answer(True))
        op("comparison", f"eq-{kind}", "op-eq", kind, 0, top, answer(False), answer(True))
        op("comparison", f"ne-{kind}", "op-ne", kind, top, top, answer(False), answer(True))
    high = 2 ** 31 - 1
    op("signed-unsigned", "i32-lt-is-unsupported", "op-lt", "i32", 1, 2, UNKNOWN, answer(True))
    op("signed-unsigned", "i32-gt-is-unsupported", "op-gt", "i32", 1, 2, UNKNOWN, answer(False))
    op("signed-unsigned", "i32-div-is-unsupported", "(op-div strict)", "i32", 4, 2, UNKNOWN, ok("i32", 2))
    op("signed-unsigned", "i32-mul-is-unsupported", "(op-mul strict)", "i32", 2, 2, UNKNOWN, ok("i32", 4))
    op("signed-unsigned", "i32-wrapping-is-unsupported", "(op-add wrapping)", "i32", 1, 1, UNKNOWN, ok("i32", 2))
    op("signed-unsigned", "i32-add-overflow", "(op-add strict)", "i32", high, 1, TRAP, ok("i32", high + 1))
    op("signed-unsigned", "i32-negative", "(op-sub strict)", "i32", 0, 1, "fail (refuse signed-range)",
       ok("i32", 0))
    rows.append(("signed-unsigned", "i32-complement-is-unsupported",
                 f"complement {{P = ℕ}} (s-int k-i32) {word('i32', 0)}", UNKNOWN, ok("i32", high)))
    rows.append(("signed-unsigned", "i32-cast-is-unsupported",
                 f"cast-word {{P = ℕ}} k-i32 k-u64 {word('i32', 1)}", UNKNOWN, ok("u64", 1)))
    rows.append(("width-type", "binary-operand-kind",
                 binary("(op-add strict)", "(s-int k-u64)", word("u32", 1), word("u64", 1)), TYPED,
                 ok("u64", 2)))
    rows.append(("width-type", "binary-word-out-of-range",
                 binary("(op-add strict)", "(s-int k-u32)", word("u32", 2 ** 32), word("u32", 0)), TYPED,
                 ok("u32", 2 ** 32)))
    rows.append(("width-type", "binary-bool-as-word",
                 binary("(op-add strict)", "(s-int k-u64)", "(v-bool true)", word("u64", 1)), TYPED,
                 ok("u64", 2)))
    rows.append(("width-type", "bool-arithmetic-is-unsupported",
                 binary("(op-add strict)", "s-bool", "(v-bool true)", "(v-bool false)"), UNKNOWN, answer(True)))
    rows.append(("width-type", "unary-bool-on-word",
                 f"complement {{P = ℕ}} s-bool {word('u64', 0)}", TYPED, answer(True)))
    rows.append(("width-type", "unary-width",
                 f"complement {{P = ℕ}} (s-int k-u32) {word('u32', 0)}", ok("u32", 2 ** 32 - 1), ok("u32", MAX)))
    rows.append(("width-type", "cast-lossy",
                 f"cast-word {{P = ℕ}} k-u64 k-u32 {word('u64', 2 ** 32)}", "fail (refuse lossy-cast)",
                 ok("u32", 0)))
    rows.append(("width-type", "cast-source-kind",
                 f"cast-word {{P = ℕ}} k-u32 k-u64 {word('u64', 1)}", TYPED, ok("u64", 1)))
    rows.append(("unknown-operation", "binary-tag-99",
                 "rvalue (con 2 (ncons (con 99 nnil) (ncons (con 3 nnil) (ncons (con 0 (ncons (num 0) nnil)) "
                 "(ncons (con 0 (ncons (num 0) nnil)) nnil)))))", "none", "some (r-not (con 3 nnil) "
                 "(MirSem.Syntax.copy 0))"))
    return rows


def claim_modules(rows):
    truths, lies, names, expected = "", "", [], []
    for index, (_, name, left, truth, lie) in enumerate(rows):
        ident = f"c-{name}"
        truths += f"\npub {ident} : {left} ≡ {truth}\n{ident} = refl\n"
        lies += f"\npub {ident} : {left} ≡ {lie}\n{ident} = refl\n"
        names.append(f"Cases.Reason_facts.{ident}")
        expected.append(("Claim_facts", ident))
    return (witness.prune(PRELUDE + truths), witness.prune(PRELUDE + lies)), names, expected


# ------------------------------------------------- programs: typing and control

# Instruction budgets that are not generous.
BUDGETS = {"budget-zero-exhausts": 0, "budget-one-returns": 1}


def step_programs():
    """(category, name, functions, arguments, true outcome, false outcome)."""
    e = edges
    U32, U64, BOOL = e.U32, e.U64, e.BOOL
    a = lambda n: f"v-int k-u64 {n}"
    flag = lambda b: f"v-bool {'true' if b else 'false'}"
    refusal = lambda why: f"saw-refusal {why}"
    returns = lambda n: f"saw-return (word {n}) []"
    rows = []

    def add(category, name, inputs, ret, locals_, statements, args, truth, lie):
        body = e.Body()
        f = e.function(inputs, ret, locals_, [body(*s) for s in statements])
        rows.append((category, name, {1: f}, args, truth, lie, None))

    def raw(category, name, code, args, truth, lie, inputs="nnil", locals_="nnil"):
        rows.append((category, name, None, args, truth, lie, (inputs, locals_, code)))

    assign = lambda d, v: ("Assign", d, v)
    use = lambda x: e.rv("Operand", x)
    plus = lambda ty, x, y: e.rv("Binary", e.binop("Add", "Strict"), ty, x, y)
    ret = lambda i: ("Return", e.copy(i))

    add("width-type", "assign-constant", [], U64, [BOOL], [assign(0, use(e.constant(U64, 7))), ret(0)],
        [], refusal("ill-typed"), returns(7))
    add("width-type", "binary-operand", [U32], U64, [U64],
        [assign(1, plus(U64, e.copy(0), e.constant(U64, 1))), ret(1)],
        ["v-int k-u32 1"], refusal("ill-typed"), returns(2))
    add("width-type", "binary-destination", [U64], U64, [U32],
        [assign(1, plus(U64, e.copy(0), e.copy(0))), ret(0)], [a(1)], refusal("ill-typed"), returns(1))
    add("width-type", "unary-operand", [U64], U64, [BOOL],
        [assign(1, e.rv("Unary", e.node("Not", wire="UnaryOp"), BOOL, e.copy(0))), ret(0)],
        [a(1)], refusal("ill-typed"), returns(1))
    add("width-type", "cast-operand", [U32], U64, [U64],
        [assign(1, e.rv("Cast", U64, e.USIZE, e.copy(0))), ret(1)],
        ["v-int k-u32 1"], refusal("ill-typed"), returns(1))
    add("width-type", "cond-on-word", [U64], U64, [],
        [("Cond", e.copy(0), (), ()), ret(0)],
        [a(1)], refusal("ill-typed"), returns(1))
    add("width-type", "return-type", [BOOL], U64, [], [ret(0)], [flag(True)],
        refusal("ill-typed"), returns(1))
    add("width-type", "argument-type", [U64], U64, [], [ret(0)], [flag(True)],
        refusal("ill-typed"), returns(1))
    add("width-type", "argument-width", [U32], U32, [], [ret(0)], [f"v-int k-u32 {2 ** 32}"],
        refusal("ill-typed"), returns(2 ** 32))
    add("width-type", "constant-out-of-range", [], U32, [U32],
        [assign(0, use(e.constant(U32, 2 ** 32))), ret(0)], [], refusal("bad-constant"), returns(2 ** 32))
    add("control-flow", "argument-count", [U64], U64, [], [ret(0)], [], refusal("arity-mismatch"), returns(0))
    add("control-flow", "source-local-out-of-bounds", [], U64, [U64], [ret(9)], [],
        refusal("bad-local"), returns(0))
    add("control-flow", "target-local-out-of-bounds", [], U64, [U64],
        [assign(9, use(e.constant(U64, 1))), ret(0)], [], refusal("bad-local"), returns(1))
    add("control-flow", "uninitialized-local", [], U64, [U64], [ret(0)], [],
        refusal("uninitialized-local"), returns(0))

    def operand(x):
        return witness.term("Operand", x)

    finish = f"instr 2 (return-op {operand(e.constant(U64, 5))})"
    raw("control-flow", "goto-out-of-bounds", f"[ instr 1 (goto 99), {finish} ]", [],
        refusal("bad-pc"), returns(5))
    raw("control-flow", "branch-target-out-of-bounds",
        f"[ instr 1 (branch {operand(e.constant(BOOL, 1))} 99 1), {finish} ]", [],
        refusal("bad-pc"), returns(5))
    both = (f"[ instr 1 (branch {operand(e.copy(0))} 1 2), "
            f"instr 2 (return-op {operand(e.constant(U64, 7))}), "
            f"instr 3 (return-op {operand(e.constant(U64, 9))}) ]")
    inputs = witness.nodes([witness.term("Ty", BOOL)])
    raw("control-flow", "branch-true-inverted", both, [flag(True)], returns(7), returns(9), inputs)
    raw("control-flow", "branch-false-inverted", both, [flag(False)], returns(9), returns(7), inputs)
    raw("control-flow", "end-of-code", "[]", [], refusal("bad-pc"), returns(0))
    raw("control-flow", "endless-loop-exhausts", "[ instr 1 (goto 0) ]", [], "saw-exhaustion", returns(0))
    raw("control-flow", "budget-zero-exhausts", f"[ {finish.replace('instr 2', 'instr 1')} ]", [],
        "saw-exhaustion", returns(5))
    raw("control-flow", "budget-one-returns", f"[ {finish.replace('instr 2', 'instr 1')} ]", [],
        returns(5), "saw-exhaustion")
    for name, ident in (("unknown-unary", "unknown-unary"), ("unknown-binary", "unknown-binary")):
        functions, args = next((f, a_) for n, f, a_, _ in e.programs() if n == ident)
        rows.append(("unknown-operation", name, functions, [t for _, t in args],
                     refusal("unknown-operation"), returns(1), None))
    return rows


def program_text(functions, raw, ret_u64):
    if raw is None:
        items = [edges.function_text(i, f) for i, f in functions.items()]
    else:
        inputs, locals_, code = raw
        items = [f"record {{ id = 1; name = []; params = 0; terms = nnil; inputs = {inputs}; "
                 f"ret = {ret_u64}; locals = {locals_}; body = nnil; code = {code} }}"]
    return (f"\nabbrev functions : List Function\nfunctions = {listing(items)}\n\n"
            "abbrev table : Table\ntable = record { records = []; depth = 0; "
            "functions = functions; declarations = [] }\n")


def program_modules(rows):
    modules, names, expected = {}, [], []
    ret_u64 = witness.term("Ty", edges.U64)
    for index, (_, name, functions, args, truth, lie, raw) in enumerate(rows):
        setup = program_text(functions, raw, ret_u64)
        run = f"observe (execute reference table {BUDGETS.get(name, 40)} (start table 1 [] {listing(args)} (heap [] [])))"
        for side, outcome in (("Reason", truth), ("Claim", lie)):
            module = f"{side}_program{index}"
            body = f"\npub run-{name} : {run} ≡ {outcome}\nrun-{name} = refl\n"
            head = edges.PROGRAM_PRELUDE.replace("unknown-operation,", "unknown-operation, bad-pc, bad-constant,")
            modules[module] = witness.prune(head + setup + body)
        names.append(f"Cases.Reason_program{index}.run-{name}")
        expected.append((f"Claim_program{index}", f"run-{name}"))
    return modules, names, expected


# -------------------------------------------------- tampered run witnesses

def witness_controls():
    """A real producer run, then one false statement about it at a time."""
    cases = {c[0]: c for c in differential.cases()}
    _, function, arity, specs, limit = cases["charge"]
    outcome, log, initial, _ = differential.run_machine(function, arity, specs, limit)
    fuel = len(log)
    if outcome.split(" ")[0] != "saw-return" or fuel < 4:
        fail("the witness case does not return")
    truth, names = lemmas("run", initial, outcome, log, fuel)

    words = list(re.finditer(r"\(word (\d+)\)", outcome))

    def bump(match):
        return outcome[:match.start()] + f"(word {int(match.group(1)) + 1})" + outcome[match.end():]

    moved = log[:2] + [(log[2][0], log[2][1] + 1)] + log[3:]
    callee = log[:2] + [(log[2][0] + 1, log[2][1])] + log[3:]
    swap = next(i for i in range(len(log) - 1) if log[i] != log[i + 1])
    swapped = log[:swap] + [log[swap + 1], log[swap]] + log[swap + 2:]
    # (name, lemma family, replacement statement parts)
    tampered = [
        ("result", "outcome", (bump(words[0]), log, fuel)),
        ("memory", "outcome", (bump(words[-1]), log, fuel)),
        ("trace-pc", "trace", (outcome, moved, fuel)),
        ("trace-function", "trace", (outcome, callee, fuel)),
        ("trace-order", "trace", (outcome, swapped, fuel)),
        ("trace-truncated", "trace", (outcome, log[:-1], fuel)),
        ("trace-extended", "trace", (outcome, log + [log[-1]], fuel)),
        ("short-budget-returns", "outcome", (outcome, log, fuel - 1)),
        ("full-budget-exhausts", "outcome", ("saw-exhaustion", log, fuel)),
        ("return-is-trap", "outcome", ("saw-trap overflow", log, fuel)),
    ]
    if words[0].start() == words[-1].start():
        fail("the witness case has no memory word to tamper with")
    modules = {"Reason_witness": module_text(truth)}
    expected = []
    for index, (name, family, (result, trace, budget)) in enumerate(tampered):
        body, _ = lemmas("run", initial, result, trace, budget)
        head, *blocks = re.split(r"\n(?=pub )", body)
        chosen = next(b for b in blocks if b.startswith(f"pub {family}-run :"))
        modules[f"Claim_witness{index}"] = module_text(head + "\n" + chosen + "\n")
        expected.append((f"Claim_witness{index}", f"{family}-run"))
    return modules, [f"Cases.Reason_witness.{n}" for n in names], expected


# ----------------------------------------------------- tampered functions

def table_controls():
    e = edges
    U32, U64 = e.U32, e.U64

    def operand(x):
        return witness.term("Operand", x)

    def rvalue(x):
        return witness.term("Rvalue", x)

    zero = operand(e.constant(U64, 0))
    inputs = witness.nodes([witness.term("Ty", U64)])

    def add(mode, x, y):
        return rvalue(e.rv("Binary", e.binop(*mode), U64, x, y))

    plain = add(("Add", "Strict"), e.copy(0), e.copy(0))
    variants = {
        "good": f"[ instr 1 (assign 1 {plain}), instr 2 (return-op {zero}) ]",
        "branch-target": f"[ instr 1 (branch {operand(e.constant(e.BOOL, 1))} 1 2), instr 2 (return-op {zero}) ]",
        "goto-target": f"[ instr 1 (goto 1) ]",
        "falls-off-the-end": f"[ instr 1 (assign 1 {plain}) ]",
        "destination-local": f"[ instr 1 (assign 2 {plain}), instr 2 (return-op {zero}) ]",
        "operand-local": f"[ instr 1 (return-op {operand(e.copy(2))}) ]",
        "constant-range": f"[ instr 1 (return-op {operand(e.constant(U32, 2 ** 32))}) ]",
        "unsupported-operator":
            f"[ instr 1 (assign 1 {add(('Rem', 'Strict'), e.copy(0), e.copy(0))}), instr 2 (return-op {zero}) ]",
        "callee-unknown": f"[ instr 1 (call 1 999999 nnil (ns [ {zero} ])), instr 2 (return-op {zero}) ]",
    }
    head = """from InstrTable.Wire use num, con, seq, nnil
from InstrTable.Terms use ns
from InstrTable.Lower use instr, assign, call, branch, goto, return-op
from InstrTable.Types use Function
from MirSem.Pinned use function-ok
from std.List use [], ◌∷◌
from std.Bool use true, false
from std.Path use ◌≡◌, refl
"""
    truths, lies, names, expected = head, head, [], []
    for name, code in variants.items():
        record = (f"\nabbrev f-{name} : Function\nf-{name} = record {{ id = 1; name = []; params = 0; "
                  f"terms = nnil; inputs = {inputs}; ret = {witness.term('Ty', U64)}; "
                  f"locals = {inputs}; body = nnil; code = {code} }}\n")
        good = name == "good"
        claim = lambda value: f"\npub check-{name} : function-ok f-{name} ≡ {value}\ncheck-{name} = refl\n"
        truths += record + claim("true" if good else "false")
        names.append(f"Cases.Reason_table.check-{name}")
        if not good:
            lies += record + claim("true")
            expected.append(("Claim_table", f"check-{name}"))
    return {"Reason_table": witness.prune(truths), "Claim_table": witness.prune(lies)}, names, expected


# ------------------------------------------------------------ source mutants

# (name, file, original text, mutant text, refused by: theorem module or "behaviour")
MUTANTS = [
    ("strict-add-wraps", "Arith", "unsigned-add strict k a b = checked k (a + b)",
     "unsigned-add strict k a b = reduced k (a + b)", "add-overflows"),
    ("strict-sub-saturates", "Arith",
     "elim (ltb a b) [ true ↦ trapped-with overflow | false ↦ done (v-int k (a - b)) ]",
     "elim (ltb a b) [ true ↦ done (v-int k 0) | false ↦ done (v-int k (a - b)) ]", "sub-underflows"),
    ("le-is-lt", "Arith", "unsigned-op op-le k a b = compared (not (ltb b a))",
     "unsigned-op op-le k a b = compared (ltb a b)", "le-exact"),
    ("divide-by-zero-is-zero", "Arith",
     "[ true ↦ trapped-with divide-by-zero | false ↦ done (v-int k (a / b)) ]",
     "[ true ↦ done (v-int k 0) | false ↦ done (v-int k (a / b)) ]", "div-by-zero"),
    ("signed-order", "Arith", "signed-op _ a b = refused unknown-operation",
     "signed-op op-lt a b = compared (ltb a b)\n  signed-op _ a b = refused unknown-operation",
     "counter-order-is-refused"),
    ("operand-range-unchecked", "Arith",
     "guard (eqb (kind-code k) (kind-code j) && ltb n (bound k)) ill-typed n",
     "guard (eqb (kind-code k) (kind-code j)) ill-typed n", "word-range"),
    ("write-unchecked", "Frame", "typed-write false v xs = refused ill-typed",
     "typed-write false v xs = done (some v ∷ xs)", "typed-write-preserves"),
    ("arguments-unchecked", "Frame", "pass false v r = refused ill-typed",
     "pass false v r = keep (some v) r", "pass-typed"),
    ("return-unchecked", "Step", "returned-value false v = refused ill-typed",
     "returned-value false v = done (e-return v)", "return-operand"),
    ("branch-arms-swapped", "Step", "(elim b [ true ↦ then-pc | false ↦ else-pc ])",
     "(elim b [ true ↦ else-pc | false ↦ then-pc ])", "behaviour"),
    ("jump-off-by-one", "Step", "commit c (e-jump target) = running (config c.mem (at-pc c.frame target) c.stack)",
     "commit c (e-jump target) = running (config c.mem (at-pc c.frame (suc target)) c.stack)", "behaviour"),
    ("fuel-off-by-one", "Run", "run zero c = exhausted",
     "run zero c = continue-with (λ d. exhausted) (step table memory c)", "behaviour"),
]


def mutant_controls(work, behaviour, behaviour_names):
    """Each wrong semantics must be refused; the unchanged one must pass."""
    positive = copy_package(mkdir(work / "mutant-none"))
    build = antt(positive, work / "mutant-none-cache")
    if not accepted(build):
        fail("the unmutated copy of the package is refused", build.stdout)
    for name, module, old, new, by in MUTANTS:
        copy = copy_package(mkdir(work / f"mutant-{name}"))
        source = copy / "src" / f"{module}.antt"
        text = source.read_text()
        if text.count(old) != 1:
            fail(f"mutant {name}: the original text occurs {text.count(old)} times")
        source.write_text(text.replace(old, new))
        build = antt(copy, work / f"mutant-{name}-cache")
        found = {(n, kind) for _, kind, n in REFUSAL.findall(build.stdout)}
        if by != "behaviour":
            if build.returncode != 1 or (by, "TypeMismatch") not in found:
                fail(f"mutant {name}: {by} was not refused as a TypeMismatch", build.stdout)
            print(f"  mutant {name:26} refused by theorem {by}")
            continue
        # No general theorem fixes this choice; true run statements must.
        cases = make_project(mkdir(work / f"mutant-{name}-runs"), behaviour)
        config = json.loads((cases / "antt-project.json").read_text())
        config["mounts"]["MirSem"] = str(copy)
        (cases / "antt-project.json").write_text(json.dumps(config))
        build = antt(cases, work / f"mutant-{name}-runs-cache")
        refused = sorted({n for _, kind, n in REFUSAL.findall(build.stdout) if kind == "TypeMismatch"}
                         & {n.rsplit(".", 1)[1] for n in behaviour_names})
        if build.returncode != 1 or not refused:
            fail(f"mutant {name}: no run statement was refused", build.stdout)
        print(f"  mutant {name:26} refused by {len(refused)} run statements, e.g. {refused[0]}")


def mkdir(path):
    path.mkdir()
    return path


# ------------------------------------------------------------- core tampering

# (name, exact core text, replacement)
TAMPERS = [
    ("boolean", '"std.Bool.true"', '"std.Bool.false"'),
    ("trap", '"MirSem.Fault.overflow"', '"MirSem.Fault.divide-by-zero"'),
    ("mode", '"MirSem.Arith.strict"', '"MirSem.Arith.wrapping"'),
    ("literal", "(\\nat 18446744073709551615)", "(\\nat 18446744073709551614)"),
]


def core_controls(work, project, cache):
    """Print a true module to core text; both kernels accept it, not a tampered one."""
    printed = subprocess.run(["antt", "print", "src/Reason_facts.antt"], cwd=project, text=True,
                             env=dict(__import__("os").environ, ANTT_CACHE_DIR=str(cache)),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if printed.returncode:
        fail("antt print", printed.stderr)
    inputs = mkdir(work / "core-inputs")
    for artifact in cache.glob("*.oantt"):
        if artifact.name not in ("Cases.Reason_facts.oantt", "Cases.oantt"):
            (inputs / artifact.name).write_bytes(artifact.read_bytes())

    def replay(label, text):
        path = mkdir(work / f"core-{label}") / "Cases.Reason_facts.core.antt"
        path.write_text(text)
        return subprocess.run(["antt-core", "--kernel", "both", "--allow-native-ext", "nat", "-j", "3",
                               str(inputs), str(path)], text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT)

    report = replay("true", printed.stdout)
    if report.returncode != 0 or not report.stdout.rstrip().endswith("passed"):
        fail("antt-core refuses the untampered core text", report.stdout)
    for name, old, new in TAMPERS:
        if old not in printed.stdout:
            fail(f"core tamper {name}: {old} does not occur")
        report = replay(name, printed.stdout.replace(old, new, 1))
        if report.returncode != 1 or "TypeMismatch" not in report.stdout:
            fail(f"core tamper {name} was not refused by antt-core", report.stdout)
        print(f"  core tamper {name:21} refused by antt-core: TypeMismatch")
    return len(TAMPERS)


# ----------------------------------------------------------------------- main

def controls(work):
    rows = facts()
    (truth, lie), fact_names, fact_claims = claim_modules(rows)
    programs = step_programs()
    program_sources, program_names, program_claims = program_modules(programs)
    witness_sources, witness_names, witness_claims = witness_controls()
    table_sources, table_names, table_claims = table_controls()

    modules = {"Reason_facts": truth, "Claim_facts": lie, **program_sources, **witness_sources,
               **table_sources}
    positive = {k: v for k, v in modules.items() if k.startswith("Reason")}
    negative = {k: v for k, v in modules.items() if k.startswith("Claim")}
    names = fact_names + program_names + witness_names + table_names
    claims = fact_claims + program_claims + witness_claims + table_claims

    true_project = make_project(mkdir(work / "true"), positive)
    true_cache = work / "true-cache"
    build = antt(true_project, true_cache)
    if not accepted(build) or "warning:" in build.stdout:
        fail("the positive twins are not all admitted", build.stdout)
    replayed(true_cache, names)
    print(f"  {len(names)} positive twins admitted and replayed in both kernels, axioms: none")

    false_project = make_project(mkdir(work / "false"), negative)
    refuted(antt(false_project, work / "false-cache"), claims)

    groups = {}
    for row in rows:
        groups[row[0]] = groups.get(row[0], 0) + 1
    for row in programs:
        groups[row[0]] = groups.get(row[0], 0) + 1
    groups["run-witness"] = len(witness_claims)
    groups["static-table"] = len(table_claims)
    if sum(groups.values()) != len(claims):
        fail("the breakdown does not add up")
    print(f"  {len(claims)} false statements refused by antt as TypeMismatch")

    behaviour = {k: v for k, v in positive.items() if k.startswith("Reason_program")}
    mutant_controls(work, behaviour, program_names)
    groups["source-mutant"] = len(MUTANTS)
    groups["core-tamper"] = core_controls(work, true_project, true_cache)
    return groups


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work")
    options = parser.parse_args()
    started = time.time()
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(options.work) if options.work else Path(scratch)
        work.mkdir(parents=True, exist_ok=True)
        groups = controls(work)
    breakdown = ", ".join(f"{k} {v}" for k, v in groups.items())
    print(f"PASS {sum(groups.values())} negative controls refused: {breakdown} "
          f"({time.time() - started:.0f}s)")


if __name__ == "__main__":
    main()
