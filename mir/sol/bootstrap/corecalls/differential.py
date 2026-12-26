#!/usr/bin/env python3
"""Run the linked routines in `Machine` and hold the AnTT summaries to it.

For every case `Machine` runs the pinned routine and this module records the
number of instructions, the result or the failure, and every memory cell. A
generated AnTT module then states, for the same entry:

* the arguments pass the real arity and type check and give the summary's frame;
* the machine is still running one instruction short of `Machine`'s count;
* running that many instructions gives `Machine`'s result and memory (by
  computation alone);
* the package's theorem, instantiated at these arguments, is that same
  statement, so its predicted value, memory and budget are `Machine`'s;
* for a failing case, the memory of the last running state is `Machine`'s.

Both stock kernels replay the modules.

    python3 -B differential.py [--only NAME] [--work DIR]
"""
import argparse
from pathlib import Path
import re
import sys
import tempfile
import time

from project import HERE, antt, antt_core, audited, make_project

sys.path.append(str(HERE.parent / "mirsem"))
import model  # noqa: E402
from model import machine, witness  # noqa: E402

MAX = 2 ** 64 - 1
WORDS = (8, 9, 10, 11)

FAILURES = {
    "strict arithmetic overflow": "faulted (trap overflow)",
    "pointer outside allocation": "faulted (refuse (memory-fault m-outside))",
    "write to static": "faulted (refuse (memory-fault m-read-only))",
}


# ------------------------------------------------------- argument descriptions

def view(words=WORDS, at=None, length=None, readonly=True):
    """A slice of a fresh array cell, `at` elements in."""
    return ("view", tuple(words), at, length, readonly)


def mutable(words=WORDS, at=None, length=None):
    return view(words, at, length, False)


def pointer(words=WORDS, at=None):
    return ("pointer", tuple(words), at, True)


def counter(n, kind="k-u64", readonly=False):
    return ("counter", kind, n, readonly)


def usize(n):
    return ("word", "k-usize", n)


def u64(n):
    return ("word", "k-u64", n)


def span(lo, hi):
    return ("record", (lo, hi))


def bound(x):
    return ("record", (x,))


# ------------------------------------------------------------------ AnTT text

def number(kind, n):
    return f"(usize {n})" if kind == "k-usize" else f"(v-int {kind} {n})"


def values(items):
    return "".join(f"(vcons {item} " for item in items) + "vnil" + ")" * len(items)


def optional(index):
    return "none" if index is None else f"(some {index})"


def listing(items):
    return f"[ {', '.join(items)} ]" if items else "[]"


class Heap:
    """The argument cells of one case, as both machines see them."""

    def __init__(self):
        self.engine = model.fresh_machine()
        self.first = len(model.CELLS)
        self.kinds = {}
        self.writable = set()

    def cell(self, value, readonly, kind):
        cell = machine.Cell(value, readonly)
        self.kinds[id(cell)] = kind
        return cell

    def position(self, cell):
        return next(i for i, c in enumerate(model.CELLS[self.first:]) if c is cell)

    def pointer(self, p):
        return (f"(ptr {self.position(p.cell)} {optional(p.index)} "
                f"{'false' if p.cell.readonly and id(p.cell) not in self.writable else 'true'})")

    def value(self, v, shape):
        """A `Machine` value of the given shape."""
        if isinstance(v, machine.Product):
            shapes = ("u64", "bool") if shape == "overflow" else (shape,) * len(v.fields)
            return f"(v-struct {v.tag} {values([self.value(f, s) for f, s in zip(v.fields, shapes)])})"
        if isinstance(v, machine.Pointer):
            return f"(v-ptr {self.pointer(v)})"
        if shape == "bool":
            return f"(v-bool {'true' if v else 'false'})"
        return number("k-u64" if shape == "u64" else "k-usize", v)

    def content(self, cell):
        kind = self.kinds.get(id(cell), "view")
        if cell.value is None:
            return "none"
        if isinstance(cell.value, (tuple, list)):
            return f"(some (v-array {values([number('k-u64', w) for w in cell.value])}))"
        if isinstance(cell.value, int):
            return f"(some {number(kind, cell.value)})"
        return f"(some {self.value(cell.value, 'view')})"

    def block(self, cell):
        return f"(block true {'true' if cell.readonly else 'false'} {self.content(cell)})"

    def memory(self):
        return f"(memory-of {listing([self.block(c) for c in model.CELLS[self.first:]])} [])"

    def build(self, spec):
        """`(Machine value, AnTT text, the names it binds)`."""
        kind = spec[0]
        if kind == "word":
            return spec[2], number(spec[1], spec[2]), {"x": str(spec[2])}
        if kind == "record":
            fields = spec[1]
            return (machine.Product(0, fields), f"(v-struct 0 {values([f'(usize {f})' for f in fields])})",
                    dict(zip(("x",) if len(fields) == 1 else ("lo", "hi"), map(str, fields))))
        if kind == "counter":
            cell = self.cell(spec[2], spec[3], spec[1])
            p = machine.Pointer(cell)
            return p, f"(v-ptr {self.pointer(p)})", {"p": self.pointer(p), "c": str(spec[2])}
        words, at, readonly = spec[1], spec[2], spec[-1]
        cell = self.cell(words, readonly, "view")
        p = machine.Pointer(cell, at)
        bound_names = {"a": str(self.position(cell)), "idx": optional(at),
                       "w": "false" if readonly else "true", "q": self.pointer(p),
                       "b": self.block(cell), "xs": values([number("k-u64", w) for w in words])}
        if kind == "pointer":
            return p, f"(v-ptr {self.pointer(p)})", bound_names
        length = len(words) - (at or 0) if spec[3] is None else spec[3]
        bound_names["n"] = str(length)
        return (machine.Product(0, (p, length)), f"(slice {self.pointer(p)} {length})", bound_names)


# ----------------------------------------------------------- package theorems

BINDER = re.compile(r"\(([^():{}]+) : ((?:[^()]|\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))*)\)")


def package():
    """Theorem -> (module, the parameters of its block), and entry frames."""
    theorems, starts = {}, {}
    for path in sorted((HERE / "src").glob("*.antt")):
        text = path.read_text()
        blocks = [(m.start(), m.group(1)) for m in re.finditer(r"^mod _ (.*?)\bwhere[ ]*$", text, re.M | re.S)]
        for m in re.finditer(r"^  pub ([\w-]+) :", text, re.M):
            header = [h for start, h in blocks if start < m.start()][-1]
            params = [(name, kind) for names, kind in BINDER.findall(header) for name in names.split()]
            theorems[m.group(1)] = (path.stem, params)
        for m in re.finditer(r"^([\w-]+-start) ((?:[\w']+ )*)= record \{ fn = ([\w-]+); env = (\[[^\]]*\])", text, re.M):
            starts[m.group(1)] = (path.stem, m.group(2).split(), m.group(3), m.group(4))
    return theorems, starts


def premise(kind):
    """The proof of a theorem's hypothesis at concrete values."""
    if kind.startswith(("open-block", "b.value", "ltb", "read ", "write ")):
        return "refl"
    if " ≤ " in kind:
        return "(at-most _ _ refl)"
    if " < " in kind:
        return "(below _ _ refl)"
    raise ValueError(f"no proof for the premise {kind!r}")


# --------------------------------------------------------------------- cases

def cases():
    """(tag, function, entry frame, theorem, arguments, result shape, extra proof arguments)."""
    INDEX = "core::slice::index::"
    IMPL = INDEX + "impl-SliceIndex-a-"
    LEN = "core::slice::impl-RefSlice-a-T-3::len"
    for tag, arg in (("four", view()), ("empty", view(())), ("offset", view(at=1, length=2))):
        yield f"len-{tag}", LEN, "len", "len-run", [arg], "usize", []

    for tag, at, i in (("first", None, 0), ("last", None, 3), ("one-past", None, 4), ("offset", 1, 2)):
        yield (f"element-{tag}", "core::slice::element", "element", "element-run",
               [pointer(at=at), usize(i)], "view", [])
    for tag, at, i in (("past", None, 5), ("offset-past", 2, 3)):
        yield (f"element-{tag}", "core::slice::element", "element", "element-outside-run",
               [pointer(at=at), usize(i)], "view", [])

    for prefix, function, arg in (
            ("split-at", "core::slice::impl-RefSlice-a-T::split_at", view),
            ("split-at-mut", "core::slice::impl-MutSlice-a-T::split_at_mut", mutable)):
        for tag, spec, k in (("zero", arg(), 0), ("middle", arg(), 2), ("end", arg(), 4),
                             ("offset", arg(at=1, length=2), 1)):
            yield f"{prefix}-{tag}", function, prefix, f"{prefix}-run", [spec, usize(k)], "view", []
        yield (f"{prefix}-past-slice", function, prefix, f"{prefix}-past-run",
               [arg(at=1, length=2), usize(3)], "view", [])
        yield (f"{prefix}-past-array", function, prefix, f"{prefix}-outside-run",
               [arg(), usize(5)], "view", [])

    for prefix, function, record in (("between", INDEX + "between", False),
                                     ("range-index", IMPL + "T-for-Range-usize::index", True)):
        for tag, spec, lo, hi, theorem in (
                ("middle", view(), 1, 3, ""), ("whole", view(), 0, 4, ""), ("empty", view(), 2, 2, ""),
                ("end-past-slice", view(at=1, length=2), 0, 3, "-past"),
                ("end-past-array", view(), 1, 9, "-outside"),
                ("reversed", view(), 3, 1, "-reversed")):
            args = [span(lo, hi), spec] if record else [spec, usize(lo), usize(hi)]
            yield f"{prefix}-{tag}", function, prefix, f"{prefix}{theorem}-run", args, "view", []

    for prefix, side, source in (("from-index", "RangeFrom", "T"), ("to-index", "RangeTo", "T"),
                                 ("mut-from-index", "RangeFrom", "mut-T"),
                                 ("mut-to-index", "RangeTo", "mut-T")):
        arg = view if source == "T" else mutable
        function = f"{IMPL}{source}-for-{side}-usize::index"
        for tag, spec, x, theorem in (
                ("zero", arg(), 0, ""), ("middle", arg(), 1, ""), ("end", arg(), 4, ""),
                ("past-slice", arg(at=1, length=2), 3, "-past"), ("past-array", arg(), 5, "-outside")):
            yield f"{prefix}-{tag}", function, prefix, f"{prefix}{theorem}-run", [bound(x), spec], "view", []

    for prefix in ("to-mut", "from-mut"):
        function = INDEX + prefix.replace("-", "_")
        for tag, spec, k, theorem in (
                ("middle", mutable(), 2, ""), ("end", mutable(), 4, ""),
                ("past-slice", mutable(at=1, length=2), 3, "-past"), ("past-array", mutable(), 5, "-outside")):
            yield f"{prefix}-{tag}", function, prefix, f"{prefix}{theorem}-run", [spec, usize(k)], "view", []

    for prefix, side, source in (("from-get", "RangeFrom", "T"), ("to-get", "RangeTo", "T"),
                                 ("mut-from-get", "RangeFrom", "mut-T"), ("mut-to-get", "RangeTo", "mut-T")):
        arg = view if source == "T" else mutable
        function = f"{IMPL}{source}-for-{side}-usize::get"
        for tag, x, which in (("zero", 0, "some"), ("middle", 2, "some"), ("end", 4, "some"),
                              ("past", 5, "none"), ("max", MAX, "none")):
            yield f"{prefix}-{tag}", function, prefix, f"{prefix}-{which}-run", [bound(x), arg()], "view", []

    for tag, lo, hi, which in (("middle", 1, 3, "some"), ("whole", 0, 4, "some"), ("empty", 4, 4, "some"),
                               ("past", 3, 9, "past"), ("reversed", 3, 1, "reversed")):
        yield (f"range-get-{tag}", IMPL + "T-for-Range-usize::get", "range-get", f"range-get-{which}-run",
               [span(lo, hi), view()], "view", [])

    OVERFLOW = "core::num::unsigned::arithmetic::impl-u64::overflowing_add"
    for tag, x, y in (("zero", 0, 0), ("plain", 2, 3), ("last-fit", MAX - 1, 1), ("carry", MAX, 1),
                      ("carry-max", MAX, MAX)):
        args = [u64(x), u64(y)]
        yield f"overflowing-add-{tag}", OVERFLOW, "overflowing-add", "overflowing-add-run", args, "overflow", []
        carry = x + y > MAX
        yield (f"overflowing-add-{tag}-flag", OVERFLOW, "overflowing-add",
               f"overflowing-add-{'carry' if carry else 'no-carry'}", args, "overflow",
               ["(at-most _ _ refl)" if carry else "(below _ _ refl)"])

    # The callers that store: not `core::`, but they make the nested mutable call.
    for tag, have, amount, readonly, theorem in (
            ("lowered", 5, 3, False, "charge-run"), ("exact", 3, 3, False, "charge-run"),
            ("refused", 2, 3, False, "charge-refused-run"), ("denied", 5, 3, True, "charge-denied-run")):
        yield (f"charge-{tag}", "emitter::charge", "charge", theorem,
               [counter(have, readonly=readonly), usize(amount)], "bool", [])
    for tag, budget, cursor, readonly, theorem in (
            ("stored", 5, 0, False, "append-run"), ("broke", 0, 0, False, "append-broke-run"),
            ("full", 5, 1, False, "append-full-run"), ("trap", 5, 2, False, "append-trap-run"),
            ("denied", 5, 0, True, "append-denied-fault")):
        # (output, cursor, words, budget). A denied output is a `&mut` view of a
        # cell that refuses writes, so the store is what faults.
        args = [("view", (0,), None, None, readonly), counter(cursor, "k-usize"), view((7,)),
                counter(budget)]
        yield f"append-{tag}", "emitter::append", "append", theorem, args, "u64", []


# -------------------------------------------------------------------- machine

def observe(function, specs, limit):
    heap = Heap()
    # `append-memory` numbers its cells budget, cursor, words, output.
    order = (3, 1, 2, 0) if function == "emitter::append" else range(len(specs))
    built = [None] * len(specs)
    for i in order:
        built[i] = heap.build(specs[i])
    if function == "emitter::append":
        cell = built[0][0].fields[0].cell
        heap.writable.add(id(cell))
        built[0] = (built[0][0], f"(slice {heap.pointer(built[0][0].fields[0])} 1)", built[0][2])
    before = heap.memory()
    log = []
    for key, code in list(heap.engine.code.items()):
        heap.engine.code[key] = model.Traced(key, code, log)
    heap.engine.remaining = limit
    ident = model.BY_NAME[function]
    generics = model.TABLE.functions[ident].value.fields[0].fields[0]
    try:
        result, failure = heap.engine.call(ident, [v for v, _, _ in built], (U64_TY,) * generics), None
    except machine.Unsupported as error:
        result, failure = None, str(error)
    return heap, built, before, log, result, failure


U64_TY = model.importer.Node("Int", (model.importer.Node("U64", (), 0, "IntTy"),), 0, "Ty")

PRELUDE = """from InstrTable.Table use producer-table
from Prim.Native.Nat use ℕ, ◌<◌, ◌≤◌
from native.Bool use ltb, leb, ltb-eq-true_iff, leb-eq-true_iff
from std.Bool use Bool, true, false
from std.List use List, [], ◌∷◌
from std.Option use none, some
from std.Path use ◌≡◌, refl
from MirSem.Value use v-bool, v-int, v-ptr, v-struct, v-array, vnil, vcons, k-u64, k-usize
from MirSem.Fault use done, trap, overflow, refuse, memory-fault
from MirSem.Frame use make-frame
from MirSem.Step use config, running, finished, faulted
from Heap.Model use block, memory-of, m-outside, m-read-only
from CoreCalls.Prelude use u64, go, alive-after, ptr, usize, slice
from CoreCalls.Append use memory-at
"""

LEMMAS = """
below : (a b : ℕ) → ltb a b ≡ true → a < b
below a b h = (ltb-eq-true_iff a b).0 h

at-most : (a b : ℕ) → leb a b ≡ true → a ≤ b
at-most a b h = (leb-eq-true_iff a b).0 h
"""


def module(tag, function, entry, theorem, specs, shape, extra, theorems, starts):
    heap, built, before, log, result, failure = observe(function, specs, 10000)
    steps = len(log)
    after = heap.memory()
    out = f"(finished {heap.value(result, shape)} {after})" if failure is None else f"({FAILURES[failure]})"
    # `Machine` needs every instruction it used, and no more. (A new machine
    # forgets this one's cells, so this comes after they are written down.)
    exact = observe(function, specs, steps)
    short = observe(function, specs, steps - 1)
    if exact[5] != failure or short[5] != "execution limit":
        raise ValueError(f"{tag}: the Python budget is not exact")

    names = {}
    for _, _, bound_names in built:
        for key, text in bound_names.items():
            # the second word of a pair of words is `y` (and the amount of `charge`)
            if key == "x" and "x" in names:
                key = "y" if entry != "charge" else "amount"
            names[key] = text
    if entry in ("split-at", "split-at-mut", "to-mut", "from-mut"):
        names["k"] = names["x"]
    if entry == "element":
        names["i"], names["p"] = names["x"], names["q"]
    if entry == "between":
        names["lo"], names["hi"] = names["x"], names["y"]
    if entry == "charge":
        names["amount"] = names["x"]
    if entry == "append":
        names = {"budget": str(specs[3][2]), "x": "7", "y": "0"}
    names.update({"m": before, "after'": after, "e": "(refuse (memory-fault m-read-only))"})

    frame_module, params, fn, env = starts[f"{entry}-start"]
    start = "(" + " ".join([f"{entry}-start"] + [names[p] for p in params if p != "dst"] + ["0"]) + ")"
    theory, header = theorems[theorem]
    applied = [names[name] if name in names and not is_premise(kind) else premise(kind) for name, kind in header]
    initial = f"(running (config {before} {start} []))"
    text = f"""
pub entered : make-frame producer-table.declarations {fn} {env} {listing([t for _, t, _ in built])} 0
    ≡ done {start}
entered = refl

pub pending : alive-after {steps - 1} {initial} ≡ true
pending = refl

pub observed : go {steps} {initial} ≡ {out}
observed = refl

pub summarized : go {steps} {initial} ≡ {out}
summarized = ({theorem} {' '.join(applied + extra)} 0 []).eq
"""
    claims = ["entered", "pending", "observed", "summarized"]
    if failure is not None:
        text += f"""
pub left-behind : memory-at (go {steps - 1} {initial}) ≡ some {after}
left-behind = refl
"""
        claims.append("left-behind")
    ident = model.BY_NAME[function]
    imports = (f"from InstrTable.Fn.{fn_module(fn)} use {fn}\n"
               f"from CoreCalls.{frame_module} use {entry}-start\n"
               f"from CoreCalls.{theory} use {theorem}\n")
    head = "-- GENERATED by differential.py from the Python model. Not committed.\n"
    return (witness.prune(head + PRELUDE + imports + LEMMAS + text), claims, steps,
            failure, {(f, pc) for f, pc in log}, ident)


def is_premise(kind):
    return (kind.startswith(("open-block", "b.value", "ltb", "read ", "write "))
            or " ≤ " in kind or " < " in kind)


def fn_module(fn):
    for path in (HERE.parent / "instrtable" / "src" / "Fn").glob("*.antt"):
        if re.search(rf"^{re.escape(fn)} =", path.read_text(), re.M):
            return path.stem
    raise ValueError(fn)


def generate(selected):
    theorems, starts = package()
    modules, report = {}, []
    for tag, function, entry, theorem, specs, shape, extra in selected:
        text, claims, steps, failure, visited, ident = module(
            tag, function, entry, theorem, specs, shape, extra, theorems, starts)
        name = "Case_" + tag.replace("-", "_")
        modules[name] = (text, claims)
        report.append((tag, function, theorem, steps, failure, visited, ident))
    return modules, report


def check(modules, work):
    project = make_project(work / "cases", {name: text for name, (text, _) in modules.items()})
    cache = work / "cache"
    build = antt(project, cache)
    summary = [l for l in build.stdout.splitlines() if "checked together" in l]
    if build.returncode or "warning:" in build.stdout or not summary or " 0 not," not in summary[-1]:
        sys.exit(build.stdout[-6000:] + "\nFAIL antt check of the differential")
    names = [f"Cases.{name}.{n}" for name, (_, ns) in modules.items() for n in ns]
    report = antt_core(cache, names)
    if not audited(report, len(names)):
        sys.exit(report.stdout[-6000:] + "\nFAIL antt-core replay of the differential")
    return summary[-1], report, names


def dead_code(core, visited):
    """Every core instruction no case ran must be one no path can reach."""
    for ident, function in core.items():
        code = machine.lower(function.value.fields[5])
        targets = {t for i in code if i[0] == "goto" for t in i[1][:1]}
        targets |= {t for i in code if i[0] == "branch" for t in (*i[2].values(), *i[3][:1])}
        for pc, instruction in enumerate(code):
            if (ident, pc) in visited:
                continue
            if instruction[0] != "goto" or pc in targets or code[pc - 1][0] != "Return":
                sys.exit(f"FAIL {function.name} instruction {pc} is reachable and was never run")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", action="append")
    parser.add_argument("--work")
    options = parser.parse_args()
    selected = [c for c in cases() if not options.only or c[0] in options.only]
    started = time.time()
    modules, report = generate(selected)
    for tag, _, theorem, steps, failure, _, _ in report:
        print(f"  {tag:32} {steps:4} steps  {theorem:32} {failure or 'returns'}")
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(options.work) if options.work else Path(scratch)
        work.mkdir(parents=True, exist_ok=True)
        summary, replay, names = check(modules, work)
    print(summary)
    for line in replay.stdout.splitlines():
        if line.startswith(("checked:", "native extensions")):
            print(line)
    core = {ident: f for ident, f in model.TABLE.functions.items() if f.name.startswith("core::")}
    visited = {(f, pc) for r in report for f, pc in r[5] if f in core}
    total = sum(len(machine.lower(f.value.fields[5])) for f in core.values())
    entered = {r[6] for r in report if r[6] in core}
    if not options.only and entered != set(core):
        sys.exit("FAIL a linked routine has no case of its own")
    if not options.only:
        dead_code(core, visited)
    failures = sum(1 for r in report if r[4])
    print(f"PASS {len(report)} runs ({len(report) - failures} return, {failures} fail), "
          f"{len(entered)} of {len(core)} core routines entered directly, "
          f"{len(visited)} of {total} core instructions executed; "
          f"{len(names)} claims in both kernels, axioms: none ({time.time() - started:.0f}s)")


if __name__ == "__main__":
    main()
