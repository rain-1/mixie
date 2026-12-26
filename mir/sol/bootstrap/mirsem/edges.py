#!/usr/bin/env python3
"""Edge cases that the pinned producer never reaches, against `Machine`.

Operator grids at zero, one and the largest words of every type, then small
synthetic functions: uninitialized locals and storage, both branch directions,
loops, calls, arity, traps inside a callee and an unknown operation. Each is
run by `Machine` and recomputed by AnTT in both stock kernels.

Where AnTT is deliberately stricter than `Machine`, the case names the
divergence and both behaviours are asserted.

    python3 -B edges.py [--work DIR]
"""
import argparse
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace

import model
from model import machine, importer, witness
from differential import listing, module_text, lemmas, erase, check

N = importer.Node


def node(kind, *fields, wire):
    return N(kind, tuple(fields), 0, wire)


UNIT_TY = node("Unit", wire="Ty")
BOOL = node("Bool", wire="Ty")
USIZE = node("Usize", wire="Ty")


def int_ty(name):
    return node("Int", node(name, wire="IntTy"), wire="Ty")


U32, U64, I32 = int_ty("U32"), int_ty("U64"), int_ty("I32")
TYPES = {"u32": (U32, "s-int k-u32", "k-u32", 2 ** 32), "u64": (U64, "s-int k-u64", "k-u64", 2 ** 64),
         "usize": (USIZE, "s-int k-usize", "k-usize", 2 ** 64),
         "i32": (I32, "s-int k-i32", "k-i32", 2 ** 31), "bool": (BOOL, "s-bool", None, 2)}


def copy(i):
    return node("Copy", i, wire="Operand")


def constant(ty, n):
    return node("Constant", ty, n, wire="Operand")


def rv(kind, *fields):
    return node(kind, *fields, wire="Rvalue")


def binop(name, mode=None):
    fields = () if mode is None else (node(mode, wire="Mode"),)
    return node(name, *fields, wire="BinaryOp")


class Body:
    """Statements with distinct byte offsets, as the decoder would give them."""

    def __init__(self):
        self.offset = 0

    def __call__(self, kind, *fields):
        self.offset += 1
        return N(kind, tuple(fields), self.offset, "Statement")


def function(inputs, ret, locals_, body, params=0, terms=()):
    value = node("Function", node("Generics", params, tuple(terms), wire="Generics"),
                 tuple(inputs), ret, tuple(locals_), node("Start", wire="Entry"), tuple(body),
                 wire="Function")
    return SimpleNamespace(value=value)


def linked(functions):
    return SimpleNamespace(functions=functions, declarations={}, entry=1)


def run_machine(functions, args, limit=10000):
    engine = model.fresh_machine(linked(functions))
    log = []
    for key, code in list(engine.code.items()):
        engine.code[key] = model.Traced(key, code, log)
    engine.remaining = limit
    try:
        return engine.call(1, args, ()), None, log
    except machine.Unsupported as error:
        return None, str(error), log
    except ZeroDivisionError:
        return None, "divide by zero", log


# ------------------------------------------------------------- operator grids

ARITHMETIC = [("Add", "Strict", "op-add strict"), ("Add", "Wrapping", "op-add wrapping"),
              ("Sub", "Strict", "op-sub strict"), ("Sub", "Wrapping", "op-sub wrapping"),
              ("Mul", "Strict", "op-mul strict"), ("Mul", "Wrapping", "op-mul wrapping"),
              ("Div", "Strict", "op-div strict"), ("Div", "Wrapping", "op-div wrapping")]
COMPARISONS = [("Eq", None, "op-eq"), ("Ne", None, "op-ne"), ("Lt", None, "op-lt"),
               ("Le", None, "op-le"), ("Gt", None, "op-gt"), ("Ge", None, "op-ge")]


def edge_words(bound):
    if bound == 2:
        return [0, 1]
    return [0, 1, 2, bound // 2, bound - 2, bound - 1]


def value(kind, n):
    return f"v-bool {'true' if n else 'false'}" if kind is None else f"v-int {kind} {n}"


def strictness(name, mode, ty):
    """Why AnTT refuses an operation that `Machine` would evaluate, if it does."""
    if ty == "bool" and name not in ("Eq", "Ne"):
        return "Machine orders and adds booleans; the typed rules do not"
    if ty == "i32" and name in ("Add", "Sub") and mode == "Wrapping":
        return "Machine ignores the wrapping mode on the signed counter"
    return None


def expected_binary(name, mode, ty, a, b):
    """The AnTT result implied by what `Machine` does, and the divergence."""
    term, _, kind, _ = TYPES[ty]
    result = term if name not in ("Eq", "Ne", "Lt", "Le", "Gt", "Ge") else BOOL
    body = Body()
    f = function([term, term], result, [result],
                 [body("Assign", 2, rv("Binary", binop(name, mode), term, copy(0), copy(1))),
                  body("Return", copy(2))])
    out, failure, _ = run_machine({1: f}, [a, b])
    stricter = strictness(name, mode, ty)
    if stricter:
        # Counted as a divergence only where Machine really does produce a value.
        return "fail (refuse unknown-operation)", stricter if failure is None else None, failure
    if failure is None:
        produced = value(None if result is BOOL else kind, out)
        return f"done ({produced})", None, failure
    if failure == "strict arithmetic overflow":
        return "fail (trap overflow)", None, failure
    if failure == "divide by zero":
        if ty == "i32":
            return "fail (refuse unknown-operation)", None, failure
        return "fail (trap divide-by-zero)", None, failure
    if failure == "signed counter range":
        # Machine folds three situations into one message.
        if name == "Add":
            return "fail (trap overflow)", None, failure
        if name == "Sub":
            return "fail (refuse signed-range)", None, failure
        return "fail (refuse unknown-operation)", None, failure
    raise ValueError(f"unmapped Machine failure {failure!r}")


GRID_PRELUDE = """from MirSem.Value use Value, k-u32, k-u64, k-usize, k-i32, v-bool, v-int
from MirSem.Fault use Res, done, fail, trap, refuse, overflow, divide-by-zero, signed-range, unknown-operation, lossy-cast
from MirSem.Arith use strict, wrapping, BinOp, op-add, op-sub, op-mul, op-div, op-eq, op-ne, op-lt, op-le, op-gt, op-ge, ScalarTy, s-bool, s-int, binary, complement, cast-word
from Prim.Native.Nat use ℕ
from std.List use List, [], ◌∷◌
from std.Bool use true, false
from std.Path use ◌≡◌, refl
"""

EACH = """
abbrev each : BinOp → ScalarTy → List (Value ℕ × Value ℕ) → List (Res (Value ℕ))
each op t [] = []
each op t (x ∷ xs) = binary op t x.0 x.1 ∷ each op t xs
"""


def grids():
    """One lemma per operator and type, each over every pair of edge words."""
    lemmas_, names, counts = [], [], {"cases": 0, "stricter": 0, "trap": 0, "refuse": 0, "value": 0}
    for name, mode, op in ARITHMETIC + COMPARISONS:
        for ty, (_, scalar, kind, bound) in TYPES.items():
            inputs, outputs = [], []
            for a in edge_words(bound):
                for b in edge_words(bound):
                    out, stricter, _ = expected_binary(name, mode, ty, a, b)
                    inputs.append(f"({value(kind, a)}, {value(kind, b)})")
                    outputs.append(out)
                    counts["cases"] += 1
                    counts["stricter"] += bool(stricter)
                    counts["trap" if "trap" in out else "refuse" if "refuse" in out else "value"] += 1
            lemma = f"{op}-{ty}".replace("op-", "bin-").replace(" ", "-")
            lemmas_.append(f"pub {lemma} : each ({op}) ({scalar}) {listing(inputs)} ≡ {listing(outputs)}\n"
                           f"{lemma} = refl\n")
            names.append(lemma)

    for ty, (term, scalar, kind, bound) in TYPES.items():
        inputs, outputs = [], []
        for a in edge_words(bound):
            body = Body()
            f = function([term], term, [term],
                         [body("Assign", 1, rv("Unary", node("Not", wire="UnaryOp"), term, copy(0))),
                          body("Return", copy(1))])
            out, failure, _ = run_machine({1: f}, [a])
            if ty == "i32":
                if failure != "Int":
                    raise ValueError("Machine no longer refuses signed complement")
                expected = "fail (refuse unknown-operation)"
            else:
                expected = f"done ({value(kind, out)})"
            inputs.append(f"complement {{P = ℕ}} ({scalar}) ({value(kind, a)})")
            outputs.append(expected)
            counts["cases"] += 1
            counts["refuse" if "refuse" in expected else "value"] += 1
        lemmas_.append(f"pub not-{ty} : {listing(inputs)} ≡ {listing(outputs)}\nnot-{ty} = refl\n")
        names.append(f"not-{ty}")

    words = {k: v for k, v in TYPES.items() if k in ("u32", "u64", "usize")}
    for src, (from_ty, _, from_kind, from_bound) in words.items():
        for dst, (to_ty, _, to_kind, to_bound) in words.items():
            inputs, outputs = [], []
            for a in sorted({0, 1, 2 ** 32 - 1, 2 ** 32, from_bound - 1} & set(range(0)) or
                            {x for x in (0, 1, 2 ** 32 - 1, 2 ** 32, from_bound - 1) if x < from_bound}):
                body = Body()
                f = function([from_ty], to_ty, [to_ty],
                             [body("Assign", 1, rv("Cast", from_ty, to_ty, copy(0))),
                              body("Return", copy(1))])
                out, failure, _ = run_machine({1: f}, [a])
                if failure is None:
                    expected = f"done (v-int {to_kind} {out})"
                elif failure == "Cast" and a >= to_bound:
                    expected = "fail (refuse lossy-cast)"
                else:
                    raise ValueError(f"unmapped cast failure {failure!r}")
                inputs.append(f"cast-word {{P = ℕ}} {from_kind} {to_kind} (v-int {from_kind} {a})")
                outputs.append(expected)
                counts["cases"] += 1
                counts["refuse" if "refuse" in expected else "value"] += 1
            lemma = f"cast-{src}-{dst}"
            lemmas_.append(f"pub {lemma} : {listing(inputs)} ≡ {listing(outputs)}\n{lemma} = refl\n")
            names.append(lemma)
    head = "-- GENERATED by edges.py from the Python model. Not committed.\n"
    text = witness.prune(head + GRID_PRELUDE + EACH + "\n" + "\n".join(lemmas_))
    return text, names, counts


# --------------------------------------------------------- synthetic programs

PROGRAM_PRELUDE = """from InstrTable.Wire use num, con, seq, nnil
from InstrTable.Terms use ns
from InstrTable.Lower use instr, assign, store, allocate, call, branch, goto, return-op
from InstrTable.Types use Function
from InstrTable.Image use Table
from MirSem.Value use k-u32, k-u64, k-usize, k-i32, v-unit, v-bool, v-int
from MirSem.Fault use trap, refuse, overflow, divide-by-zero, uninitialized-local, unknown-operation, arity-mismatch, signed-range, bad-local, ill-typed, memory-fault, Res, done, fail
from MirSem.Reference use Ptr, Heap, heap, reference, word, product, tuple, pointer, snil, scons, saw-return, saw-trap, saw-refusal, saw-exhaustion, observe
from MirSem.Run use start, execute, trace
from MirSem.Step use Config
from Prim.Native.Nat use ℕ
from std.List use List, [], ◌∷◌
from std.Option use none, some
from std.Bool use true, false
from std.Path use ◌≡◌, refl
"""


def function_text(ident, f):
    generics, inputs, ret, locals_, _, body = f.value.fields
    params, terms = generics.fields
    code = [witness.instruction(row) for row in witness.lower_offsets(body)]
    witness.agrees(witness.lower_offsets(body), machine.lower(body))

    def nodes(wire, values):
        return witness.nodes([witness.term(wire, v) for v in values])

    return (f"record {{ id = {ident}; name = []; params = {params}; terms = {nodes('Term', terms)}; "
            f"inputs = {nodes('Ty', inputs)}; ret = {witness.term('Ty', ret)}; "
            f"locals = {nodes('Ty', locals_)}; body = nnil; code = {listing(code)} }}")


def programs():
    """(name, functions, arguments, expected AnTT outcome or None, note)."""
    top = 2 ** 64 - 1
    a = lambda n: (n, f"v-int k-u64 {n}")
    flag = lambda b: (int(b), f"v-bool {'true' if b else 'false'}")
    counter = lambda n: (n, f"v-int k-i32 {n}")

    b = Body()
    yield "unassigned-local", {1: function([], U64, [U64], [b("Return", copy(0))])}, [], None

    b = Body()
    chosen = function([BOOL], U64, [U64], [
        b("Cond", copy(0), (b("Assign", 1, rv("Operand", constant(U64, 7))),),
          (b("Assign", 1, rv("Operand", constant(U64, 9))),)),
        b("Return", copy(1))])
    yield "branch-true", {1: chosen}, [flag(True)], None
    yield "branch-false", {1: chosen}, [flag(False)], None

    b = Body()
    half = function([BOOL], U64, [U64], [
        b("Cond", copy(0), (b("Assign", 1, rv("Operand", constant(U64, 7))),), ()),
        b("Return", copy(1))])
    yield "one-armed-assigned", {1: half}, [flag(True)], None
    yield "one-armed-unassigned", {1: half}, [flag(False)], None

    def strict_binary(name, mode, ty):
        body = Body()
        return function([ty, ty], ty, [ty], [
            body("Assign", 2, rv("Binary", binop(name, mode), ty, copy(0), copy(1))),
            body("Return", copy(2))])

    yield "max-plus-zero", {1: strict_binary("Add", "Strict", U64)}, [a(top), a(0)], None
    yield "max-plus-one", {1: strict_binary("Add", "Strict", U64)}, [a(top), a(1)], None
    yield "max-plus-one-wrapping", {1: strict_binary("Add", "Wrapping", U64)}, [a(top), a(1)], None
    yield "zero-minus-one", {1: strict_binary("Sub", "Strict", U64)}, [a(0), a(1)], None
    yield "divide-by-zero", {1: strict_binary("Div", "Strict", U64)}, [a(1), a(0)], None

    def count(step):
        body = Body()
        return function([I32], I32, [I32], [
            body("Assign", 1, rv("Binary", binop(step, "Strict"), I32, copy(0), constant(I32, 1))),
            body("Return", copy(1))])

    yield "counter-up", {1: count("Add")}, [counter(1)], None
    yield "counter-down-to-zero", {1: count("Sub")}, [counter(1)], None
    yield "counter-below-zero", {1: count("Sub")}, [counter(0)], None
    yield "counter-overflow", {1: count("Add")}, [counter(2 ** 31 - 1)], None

    b = Body()
    yield "endless-loop", {1: function([], UNIT_TY, [], [b("Loop", ())])}, [], None

    b = Body()
    countdown = function([U64], U64, [BOOL, U64], [
        b("Loop", (
            b("Assign", 1, rv("Binary", binop("Eq"), U64, copy(0), constant(U64, 0))),
            b("Cond", copy(1), (b("Return", copy(0)),), ()),
            b("Assign", 0, rv("Binary", binop("Sub", "Strict"), U64, copy(0), constant(U64, 1))))),
    ])
    yield "countdown", {1: countdown}, [a(5)], None

    def calling(callee_inputs, arguments, callee_body=None):
        body = Body()
        caller = function([U64], U64, [U64], [
            body("Call", 1, node("Function", 2, (), wire="FunctionRef"), tuple(arguments)),
            body("Return", copy(1))])
        inner = Body()
        statements = callee_body(inner) if callee_body else [inner("Return", copy(0))]
        callee = function(callee_inputs, U64, [U64], statements)
        return {1: caller, 2: callee}

    yield "call-returns", calling([U64], [copy(0)]), [a(3)], None
    yield "call-too-few", calling([U64], []), [a(3)], None
    yield "call-too-many", calling([U64], [copy(0), copy(0)]), [a(3)], None
    yield "callee-traps", calling([U64], [copy(0)], lambda s: [
        s("Assign", 1, rv("Binary", binop("Add", "Strict"), U64, copy(0), constant(U64, top))),
        s("Return", copy(1))]), [a(1)], None
    yield "callee-unassigned", calling([U64], [copy(0)], lambda s: [s("Return", copy(1))]), [a(1)], None

    b = Body()
    place = node("Place", copy(1), U64, (), wire="Place")
    yield "uninitialized-storage", {1: function([], U64, [U64, node("NonNull", wire="Ty")], [
        b("WithStorage", 1, U64, (b("Assign", 0, rv("Load", place)), b("Return", copy(0))))])}, [], None

    b = Body()
    stored = function([U64], U64, [U64, node("NonNull", wire="Ty")], [
        b("WithStorage", 2, U64, (
            b("Store", node("Place", copy(2), U64, (), wire="Place"), copy(0)),
            b("Assign", 1, rv("Load", node("Place", copy(2), U64, (), wire="Place"))),
            b("Return", copy(1))))])
    yield "store-then-load", {1: stored}, [a(top)], None

    b = Body()
    negate = function([U64], U64, [U64], [
        b("Assign", 1, rv("Unary", node("Neg", wire="UnaryOp"), U64, copy(0))), b("Return", copy(1))])
    yield "unknown-unary", {1: negate}, [a(1)], None
    # `Machine` evaluates remainder, which the pinned wire grammar does not admit.
    yield "unknown-binary", {1: strict_binary("Rem", "Strict", U64)}, [a(7), a(2)], (
        "saw-refusal unknown-operation")


MESSAGES = {"arity": "saw-refusal arity-mismatch", "divide by zero": "saw-trap divide-by-zero",
            "Unary": "saw-refusal unknown-operation"}


def expected_outcome(name, out, failure):
    if failure is None:
        cells = listing(["none" if c.value is None else f"some {erase(c.value, {})}" for c in model.CELLS])
        return f"saw-return {erase(out, {})} {cells}"
    if failure == "signed counter range":
        return {"counter-below-zero": "saw-refusal signed-range",
                "counter-overflow": "saw-trap overflow"}[name]
    if failure in MESSAGES:
        return MESSAGES[failure]
    return model.OUTCOMES[failure]


def program_modules():
    modules, report = {}, []
    for name, functions, args, override in programs():
        out, failure, log = run_machine(functions, [v for v, _ in args], 200 if "loop" in name else 10000)
        outcome = override or expected_outcome(name, out, failure)
        fuel = len(log)
        if override is None and failure != "execution limit":
            if run_machine(functions, [v for v, _ in args], fuel)[1:] != (failure, log):
                raise ValueError(f"{name}: the Python budget is not exact")
            if fuel and run_machine(functions, [v for v, _ in args], fuel - 1)[1] != "execution limit":
                raise ValueError(f"{name}: the Python model needs less fuel than it used")
        if override:
            if failure is not None:
                raise ValueError(f"{name}: Machine now refuses this too")
            # AnTT stops at the refused instruction; Machine carries on.
            fuel, log = 1, log[:1]
        table = "table"
        text = (f"\nabbrev functions : List Function\nfunctions = "
                f"{listing([function_text(i, f) for i, f in functions.items()])}\n\n"
                f"abbrev table : Table\ntable = record {{ records = []; depth = 0; "
                f"functions = functions; declarations = [] }}\n")
        initial = (1, "[]", listing([t for _, t in args]), "heap [] []")
        body, names = lemmas(name, initial, outcome, log, fuel, table)
        module = "Edge_" + name.replace("-", "_")
        modules[module] = (module_text(body, PROGRAM_PRELUDE, table, text), names)
        report.append((name, fuel, outcome, failure, bool(override)))
    return modules, report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work")
    options = parser.parse_args()
    started = time.time()
    grid, grid_names, counts = grids()
    modules, report = program_modules()
    modules["Grid"] = (grid, grid_names)
    for name, fuel, outcome, failure, stricter in report:
        print(f"  {name:24} {fuel:4} steps  {outcome.split(' [')[0][:60]:60} "
              f"Machine: {failure or 'returns'}{'  [AnTT stricter]' if stricter else ''}")
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(options.work) if options.work else Path(scratch)
        summary, replay, names = check(modules, work)
    print(summary)
    for line in replay.stdout.splitlines():
        if line.startswith(("checked:", "native extensions")):
            print(line)
    print(f"PASS operator grids: {counts}; {len(report)} synthetic programs; "
          f"{len(names)} claims in both kernels, axioms: none ({time.time() - started:.0f}s)")


if __name__ == "__main__":
    main()
