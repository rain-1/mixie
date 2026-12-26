#!/usr/bin/env python3
"""Run real producer functions in `Machine` and in the AnTT transitions.

For each case the Python model records the sequence of executed (function, pc),
the outcome and every memory cell. AnTT must compute the same three things from
the RIV-128 table, by `refl`, and must report exhaustion with one unit less fuel.
Both stock kernels then replay the generated modules.

    python3 -B differential.py [--only NAME] [--work DIR]
"""
import argparse
from pathlib import Path
import sys
import tempfile
import time

import model
from model import machine, importer, witness
sys.path.append(str(model.BASE / "semantics"))
from reference import Program  # noqa: E402
from project import antt, antt_core, audited, make_project

U64 = "u64"
MAX = 2 ** 64 - 1


def listing(items):
    return f"[ {', '.join(items)} ]" if items else "[]"


# ------------------------------------------------------- argument descriptions

def word(n, kind="k-u64"):
    return ("word", kind, n)


def usize(n):
    return word(n, "k-usize")


def u64(n):
    return word(n, "k-u64")


def view(words, readonly=True):
    """A slice: (pointer to a fresh array cell, length)."""
    return ("slice", list(words), readonly)


def box(words, readonly=False):
    """A bare pointer to a fresh cell holding an array."""
    return ("pointer", list(words), readonly)


def counter(n, kind="k-u64"):
    """A pointer to a fresh cell holding one word."""
    return ("counter", kind, n)


def record(tag, *fields):
    return ("record", tag, list(fields))


class Builder:
    """Builds one argument twice: as Python values and as AnTT text."""

    def __init__(self, first_cell):
        self.cells = []
        self.first = first_cell

    def cell(self, words, readonly):
        items = " ".join(f"(vcons (v-int k-u64 {w})" for w in words)
        value = "v-array vnil"
        if words:
            value = f"v-array {items} vnil{')' * len(words)}"
        self.cells.append(f"cell {'true' if readonly else 'false'} (some ({value}))")
        return self.first + len(self.cells) - 1

    def build(self, spec):
        kind = spec[0]
        if kind == "word":
            return spec[2], f"v-int {spec[1]} {spec[2]}"
        if kind == "slice":
            value = machine.slice_arg(spec[1], spec[2])
            index = self.cell(spec[1], spec[2])
            return value, (f"v-struct 0 (vcons (v-ptr (ptr {index} none [])) "
                           f"(vcons (v-int k-usize {len(spec[1])}) vnil))")
        if kind == "pointer":
            value = machine.Pointer(machine.Cell(tuple(spec[1]), spec[2]))
            index = self.cell(spec[1], spec[2])
            return value, f"v-ptr (ptr {index} none [])"
        if kind == "counter":
            value = machine.Pointer(machine.Cell(spec[2], False))
            self.cells.append(f"cell false (some (v-int {spec[1]} {spec[2]}))")
            return value, f"v-ptr (ptr {self.first + len(self.cells) - 1} none [])"
        if kind == "record":
            built = [self.build(f) for f in spec[2]]
            text = "".join(f"(vcons ({t}) " for _, t in built) + "vnil" + ")" * len(built)
            return machine.Product(spec[1], tuple(v for v, _ in built)), f"v-struct {spec[1]} {text}"
        raise ValueError(kind)


# ------------------------------------------------------------------- erasure

def shapes(items):
    return "".join(f"(scons {x} " for x in items) + "snil" + ")" * len(items)


def pointer_parts(p, index_of):
    fields = []
    while isinstance(p, machine.Field):
        fields.insert(0, (p.tag, p.index))
        p = p.base
    index = "none" if p.index is None else f"(some {p.index})"
    path = listing([f"({t}, {i})" for t, i in fields])
    return f"(pointer {index_of[id(p.cell)]} {index} {path})"


def erase(value, index_of):
    if isinstance(value, (bool, int)):
        return f"(word {int(value)})"
    if isinstance(value, machine.Product):
        return f"(product {value.tag} {shapes([erase(x, index_of) for x in value.fields])})"
    if isinstance(value, (tuple, list)):
        return f"(tuple {shapes([erase(x, index_of) for x in value])})"
    if isinstance(value, (machine.Pointer, machine.Field)):
        return pointer_parts(value, index_of)
    raise ValueError(f"cannot erase {value!r}")


# --------------------------------------------------------------------- cases

U64_TY = importer.Node("Int", (importer.Node("U64", (), 0, "IntTy"),), 0, "Ty")
U64_NODE = "con 6 (ncons (con 3 nnil) nnil)"


def programs():
    """Interpreter images in the word format of ../semantics/reference.py."""
    def image(static, inputs, registers, *code):
        return Program(static, inputs, registers, code).to_words()

    yield "refuse", image((), 0, 0, ("refuse",)), []
    yield "back-edge", image((), 1, 2, ("branch", 1, 3, 1), ("const", 1, 1), ("jump", 0), ("return", 1)), []
    yield "self-branch", image((), 1, 1, ("branch", 0, 0, 1), ("return", 0)), []
    yield "jump-loop", image((), 0, 0, ("jump", 0)), []
    yield "static-add", image(("word",) * 2, 0, 2, ("static", 0, 1), ("const", 1, 1), ("emit", 1),
                              ("add", 0, 0, 1), ("return", 0)), [0, MAX]
    yield "load-eq", image(("word",), 1, 3, ("static", 1, 0), ("load", 2, 0), ("eq", 2, 2, 1),
                           ("branch", 2, 4, 5), ("emit", 1), ("return", 2)), [17]
    yield "diamond", image((), 1, 2, ("branch", 0, 1, 3), ("const", 1, 1), ("jump", 4), ("const", 1, 0),
                           ("branch", 1, 5, 6), ("return", 1), ("refuse",)), []


def cases():
    """(name, function, generic parameters, arguments, fuel limit)."""
    some_words = [8, 9, 10, 11]
    yield "len", "core::slice::impl-RefSlice-a-T-3::len", 1, [view(some_words)], 100
    yield "len-empty", "core::slice::impl-RefSlice-a-T-3::len", 1, [view([])], 100
    for name, a, b in (("zero", 0, 0), ("plain", 2, 3), ("max", MAX - 1, 1),
                       ("carry", MAX, 1), ("carry-max", MAX, MAX)):
        yield (f"overflowing-add-{name}", "core::num::unsigned::arithmetic::impl-u64::overflowing_add",
               0, [u64(a), u64(b)], 100)
    yield "between", "core::slice::index::between", 1, [view(some_words), usize(1), usize(3)], 200
    yield "between-reversed", "core::slice::index::between", 1, [view(some_words), usize(3), usize(1)], 200
    yield "between-outside", "core::slice::index::between", 1, [view(some_words), usize(1), usize(9)], 200
    for name, mid in (("zero", 0), ("middle", 2), ("end", 4), ("past", 5)):
        yield f"split-at-{name}", "core::slice::impl-RefSlice-a-T::split_at", 1, [view(some_words), usize(mid)], 200
        yield (f"split-at-mut-{name}", "core::slice::impl-MutSlice-a-T::split_at_mut", 1,
               [view(some_words, False), usize(mid)], 200)
    yield ("range-index", "core::slice::index::impl-SliceIndex-a-T-for-Range-usize::index", 1,
           [record(0, usize(1), usize(3)), view(some_words)], 200)
    yield ("range-get-outside", "core::slice::index::impl-SliceIndex-a-T-for-Range-usize::get", 1,
           [record(0, usize(3), usize(9)), view(some_words)], 200)
    yield ("range-to-index", "core::slice::index::impl-SliceIndex-a-T-for-RangeTo-usize::index", 1,
           [record(0, usize(3)), view(some_words)], 200)
    yield ("range-from-get", "core::slice::index::impl-SliceIndex-a-T-for-RangeFrom-usize::get", 1,
           [record(0, usize(4)), view(some_words)], 200)
    yield "element", "core::slice::element", 1, [box(some_words), usize(3)], 100
    yield "element-past", "core::slice::element", 1, [box(some_words), usize(5)], 100
    for name, args in (("zero", (0, 0, 0)), ("one", (1, 2, 3)), ("max", (MAX, MAX, MAX))):
        yield f"select-{name}", "emitter::rewrite::select", 0, [u64(x) for x in args], 100
        yield f"classify-{name}", "emitter::rewrite::classify", 0, [u64(x) for x in args], 200
    yield "copy-words", "projection::copy_words", 0, [view(some_words), view([0] * 4, False)], 500
    yield "copy-words-short", "projection::copy_words", 0, [view(some_words), view([0] * 2, False)], 500
    yield "copy-words-read-only", "projection::copy_words", 0, [view(some_words), view([0] * 4)], 500
    yield "image-length", "emitter::image_length", 0, [view(range(1, 9)), usize(8)], 500
    yield "image-length-overflow", "emitter::image_length", 0, [view([MAX] * 6), usize(6)], 500
    yield "charge", "emitter::charge", 0, [counter(5), usize(3)], 100
    yield "charge-refused", "emitter::charge", 0, [counter(2), usize(3)], 100
    mutable = view(some_words, False)
    index = "core::slice::index::impl-SliceIndex-a-"
    yield "from-mut", "core::slice::index::from_mut", 1, [mutable, usize(2)], 200
    yield "range-from-index", index + "T-for-RangeFrom-usize::index", 1, [record(0, usize(1)), view(some_words)], 200
    yield "range-from-index-mut", index + "mut-T-for-RangeFrom-usize::index", 1, [record(0, usize(1)), mutable], 200
    yield "range-from-get-mut", index + "mut-T-for-RangeFrom-usize::get", 1, [record(0, usize(5)), mutable], 200
    yield "range-to-get", index + "T-for-RangeTo-usize::get", 1, [record(0, usize(2)), view(some_words)], 200
    yield "range-to-get-mut", index + "mut-T-for-RangeTo-usize::get", 1, [record(0, usize(4)), mutable], 200
    # The linked producer's own entry on small interpreter images. These reach
    # the template compiler, both analyses, and the emitter.
    for name, image, dynamic in programs():
        yield (f"specialize-{name}", "projection::project", 0,
               [u64(image[0]), view(image), view(dynamic), view([97] * 32, False),
                view([31] * 1200, False)], 100000)


def prepare(function, arity, specs):
    """A fresh machine, the Python arguments and the AnTT initial heap."""
    engine = model.fresh_machine()
    statics = list(engine.statics.items())
    index_of = {id(c): i for i, c in enumerate(model.CELLS)}
    heap = []
    for i, cell in enumerate(model.CELLS):
        ident = next(k for k, p in statics if p.cell is cell)
        items = "".join(f"(vcons (v-int k-u64 {w}) " for w in cell.value)
        heap.append(f"cell true (some (v-array {items}vnil{')' * len(cell.value)}))")
    builder = Builder(len(heap))
    built = [builder.build(s) for s in specs]
    heap += builder.cells
    table = listing([f"({ident}, {index_of[id(p.cell)]})" for ident, p in statics])
    ident = model.BY_NAME[function]
    params = (U64_TY,) * arity
    heap_text = f"heap {listing(heap)} {table}"
    env = listing([U64_NODE] * arity)
    args = listing([t for _, t in built])
    return engine, ident, params, [v for v, _ in built], (ident, env, args, heap_text)


def run_machine(function, arity, specs, limit):
    """Outcome, trace, erased memory and the AnTT initial state."""
    engine, ident, params, values, initial = prepare(function, arity, specs)
    log = []
    for key, code in list(engine.code.items()):
        engine.code[key] = model.Traced(key, code, log)
    engine.remaining = limit
    try:
        result, failure = engine.call(ident, values, params), None
    except machine.Unsupported as error:
        result, failure = None, str(error)
    except ZeroDivisionError:
        result, failure = None, "divide by zero"
    index_of = {id(cell): i for i, cell in enumerate(model.CELLS)}
    if failure is None:
        memory = listing(["none" if c.value is None else f"some {erase(c.value, index_of)}"
                          for c in model.CELLS])
        outcome = f"saw-return {erase(result, index_of)} {memory}"
    else:
        outcome = model.OUTCOMES[failure]
    return outcome, log, initial, failure


PRELUDE = """from InstrTable.Table use producer-table
from InstrTable.Wire use con, nnil, ncons
from MirSem.Value use k-u64, k-usize, v-int, v-ptr, v-struct, v-array, vnil, vcons
from MirSem.Fault use overflow, divide-by-zero, uninitialized-local, memory-fault, Res, done, fail
from MirSem.Reference use Ptr, ptr, Heap, heap, cell, reference, word, product, tuple, pointer, snil, scons, saw-return, saw-trap, saw-refusal, saw-exhaustion, observe
from MirSem.Run use start, execute, trace
from MirSem.Step use Config
from Prim.Native.Nat use ℕ
from std.List use List, [], ◌∷◌
from std.Option use none, some
from std.Bool use true, false
from std.Path use ◌≡◌, refl
"""

TRACED = """
abbrev traced : ℕ → Res (Config Ptr Heap) → List (ℕ × ℕ)
traced fuel (done c) = trace reference {table} fuel c
traced fuel (fail e) = []
"""


def module_text(body, prelude=PRELUDE, table="producer-table", setup=""):
    """A generated module whose `use` lines name only what it mentions."""
    head = "-- GENERATED by differential.py from the Python model. Not committed.\n"
    return witness.prune(head + prelude + setup + TRACED.format(table=table) + body)


def lemmas(tag, initial, outcome, log, fuel, table="producer-table"):
    ident, env, args, heap = initial
    steps = len(log)
    pairs = listing([f"({f}, {pc})" for f, pc in log])
    out = f"""
abbrev state-{tag} : Res (Config Ptr Heap)
state-{tag} = start {table} {ident} {env} {args} ({heap})

pub outcome-{tag} : observe (execute reference {table} {fuel} state-{tag}) ≡ {outcome}
outcome-{tag} = refl

pub trace-{tag} : traced {fuel} state-{tag} ≡ {pairs}
trace-{tag} = refl
"""
    names = [f"outcome-{tag}", f"trace-{tag}"]
    if outcome != "saw-exhaustion" and steps:
        out += f"""
pub budget-{tag} : observe (execute reference {table} {steps - 1} state-{tag}) ≡ saw-exhaustion
budget-{tag} = refl
"""
        names.append(f"budget-{tag}")
    return out, names


def generate(selected):
    modules, report = {}, []
    for tag, function, arity, specs, limit in selected:
        outcome, log, initial, failure = run_machine(function, arity, specs, limit)
        if outcome == "saw-exhaustion" and failure == "execution limit":
            raise ValueError(f"{tag}: fuel {limit} is too small for a comparison")
        if outcome == "signed":
            raise ValueError(f"{tag}: unexpected signed counter refusal")
        fuel = len(log)
        # The exact budget: `Machine` needs every step it took, and no more.
        if run_machine(function, arity, specs, fuel)[:2] != (outcome, log):
            raise ValueError(f"{tag}: the Python budget is not exact")
        if fuel and run_machine(function, arity, specs, fuel - 1)[0] != "saw-exhaustion":
            raise ValueError(f"{tag}: the Python model needs less fuel than it used")
        body, names = lemmas(tag, initial, outcome, log, fuel)
        module = "Case_" + tag.replace("-", "_")
        modules[module] = (module_text(body), names)
        report.append((tag, function, fuel, outcome.split(" ")[0], failure, set(log)))
    return modules, report


def check(modules, work):
    """Both stock kernels on the generated modules. Returns the named claims."""
    project = make_project(work / "cases", {name: text for name, (text, _) in modules.items()})
    cache = work / "cache"
    build = antt(project, cache)
    summary = [l for l in build.stdout.splitlines() if "checked together" in l]
    if build.returncode or "warning:" in build.stdout or not summary or " 0 not," not in summary[0]:
        sys.exit(build.stdout[-6000:] + "\nFAIL antt check of the differential")
    names = [f"Cases.{module}.{n}" for module, (_, ns) in modules.items() for n in ns]
    report = antt_core(cache, names)
    if not audited(report, len(names)):
        sys.exit(report.stdout[-6000:] + "\nFAIL antt-core replay of the differential")
    return summary[0], report, names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", action="append")
    parser.add_argument("--work")
    options = parser.parse_args()
    selected = [c for c in cases() if not options.only or c[0] in options.only]
    started = time.time()
    modules, report = generate(selected)
    for tag, function, fuel, outcome, failure, _ in report:
        print(f"  {tag:28} {fuel:6} steps  {outcome}{'  (' + failure + ')' if failure else ''}")
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(options.work) if options.work else Path(scratch)
        summary, replay, names = check(modules, work)
    print(summary)
    for line in replay.stdout.splitlines():
        if line.startswith(("checked:", "native extensions")):
            print(line)
    steps = sum(r[2] for r in report)
    kinds = {}
    for r in report:
        kinds[r[3]] = kinds.get(r[3], 0) + 1
    print(f"PASS {len(report)} runs of real producer functions, {steps} instructions, outcomes {kinds}; "
          f"{len(names)} claims in both kernels, axioms: none ({time.time() - started:.0f}s)")
    covered = set().union(*(r[5] for r in report))
    functions = model.TABLE.functions
    total = sum(len(machine.lower(f.value.fields[5])) for f in functions.values())
    print(f"coverage: {len(covered)} of {total} producer instructions, in "
          f"{len({f for f, _ in covered})} of {len(functions)} functions")


if __name__ == "__main__":
    main()
