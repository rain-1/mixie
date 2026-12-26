#!/usr/bin/env python3
"""Find certificates for the pilots and write them as AnTT modules.

Untrusted. `../producer7/symbolic.py` (z3) says which branch arms are feasible,
a mirror of `src/Step.antt` recomputes the symbolic states, and z3 looks for
the multipliers that prove each arithmetic side condition. None of that is
part of a replay: the generated modules carry plain data, and the kernel
recomputes every state and checks every piece of evidence itself.

    witness.py            write src/Pilot/*Cert.antt
    witness.py --check    fail unless the committed modules are what it writes
"""
from pathlib import Path
import argparse
import re
import sys

import z3

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path[:0] = [str(BASE / "producer7"), str(BASE / "mirsem")]
sys.dont_write_bytecode = True

import model  # noqa: E402
import symbolic  # noqa: E402

TOP = 2**64 - 1


class Rejected(Exception):
    pass


# ---------------------------------------------------------------- terms

def var(i):
    return ("t-var", i)


def lit(n):
    return ("t-lit", n)


def add(a, b):
    return ("t-add", a, b)


def mul(a, b):
    return ("t-mul", a, b)


def sel(array, stores, index):
    return ("t-sel", array, stores, index)


def show(x):
    """A constructor application as AnTT text."""
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return "[ " + ", ".join(map(show, x)) + " ]" if x else "[]"
    if len(x) == 1:
        return x[0]
    return "(" + " ".join([x[0], *map(show, x[1:])]) + ")"


def pairs(x):
    return "[ " + ", ".join(f"({i}, {m})" for i, m in x) + " ]" if x else "[]"


def evidence(x):
    return "[ " + ", ".join(map(pairs, x)) + " ]" if x else "[]"


def linear(t):
    """`lin` of src/Linear.antt: a constant and (coefficient, atom) pairs."""
    match t[0]:
        case "t-lit":
            return t[1], {}
        case "t-add":
            (k, a), (j, b) = linear(t[1]), linear(t[2])
            out = dict(a)
            for atom, c in b.items():
                out[atom] = out.get(atom, 0) + c
            return k + j, out
        case "t-mul":
            for this, other in ((t[1], t[2]), (t[2], t[1])):
                if this[0] == "t-lit":
                    k, a = linear(other)
                    return this[1] * k, {atom: this[1] * c for atom, c in a.items()}
    return 0, {t: 1}


def prove(facts, a, b):
    """Multipliers of `fle` facts that give a <= b, or None."""
    usable = [(i, linear(f[1]), linear(f[2])) for i, f in enumerate(facts) if f[0] == "fle"]
    goal_left, goal_right = linear(a), linear(b)
    search = z3.Optimize()
    search.set(timeout=20000)
    m = [z3.Int(f"m{i}") for i, _, _ in usable]
    search.add(*[x >= 0 for x in m])
    left_k = goal_left[0] + z3.Sum([x * r[0] for x, (_, _, r) in zip(m, usable)])
    right_k = goal_right[0] + z3.Sum([x * l[0] for x, (_, l, _) in zip(m, usable)])
    search.add(left_k <= right_k)
    atoms = set(goal_left[1])
    for _, l, r in usable:
        atoms |= set(l[1]) | set(r[1])
    for atom in sorted(atoms, key=repr):
        left = goal_left[1].get(atom, 0) + z3.Sum(
            [x * r[1].get(atom, 0) for x, (_, _, r) in zip(m, usable)])
        right = goal_right[1].get(atom, 0) + z3.Sum(
            [x * l[1].get(atom, 0) for x, (_, l, _) in zip(m, usable)])
        search.add(left <= right)
    search.minimize(z3.Sum(m) if m else z3.IntVal(0))
    if search.check() != z3.sat:
        return None
    found = search.model()
    return [(i, found.eval(x, model_completion=True).as_long())
            for x, (i, _, _) in zip(m, usable)
            if found.eval(x, model_completion=True).as_long()]


def need(facts, a, b, what):
    found = prove(facts, a, b)
    if found is None:
        raise Rejected(f"no linear evidence for {what}: {show(a)} <= {show(b)}")
    return found


def refute(facts):
    found = prove(facts, lit(1), lit(0))
    if found is not None:
        return ("r-false", pairs(found))
    for i, fact in enumerate(facts):
        if fact[0] == "fne":
            one, two = prove(facts, fact[1], fact[2]), prove(facts, fact[2], fact[1])
            if one is not None and two is not None:
                return ("r-ne", i, pairs(one), pairs(two))
    return None


# ------------------------------------------- the mirror of src/Step.antt

def kind_of(ty):
    if ty.kind == "Usize":
        return "k-usize"
    if ty.kind == "Int" and ty.fields[0].kind == "U64":
        return "k-u64"
    raise Rejected(f"type outside the fragment: {ty.kind}")


class State:
    def __init__(self, pc, slots, blocks, facts):
        self.pc, self.slots, self.blocks, self.facts = pc, slots, blocks, facts

    def copy(self, **change):
        fields = dict(pc=self.pc, slots=list(self.slots), blocks=list(self.blocks),
                      facts=list(self.facts))
        fields.update(change)
        return State(**fields)

    def text(self):
        slots = [("sl-none",) if s is None else s for s in self.slots]
        return f"state {self.pc}\n        {show(slots)}\n        {show(self.blocks)}\n        {show(self.facts)}"


def value(v):
    return ("sl-val", v)


def read(state, i):
    slot = state.slots[i]
    if slot is None or slot[0] != "sl-val":
        raise Rejected(f"slot {i} cannot be read at {state.pc}")
    return slot[1]


def operand(state, x):
    if x.kind == "Copy":
        return read(state, x.fields[0])
    ty, n = x.fields
    if ty.kind == "Bool":
        return ("v-flag", ("f-lit", n == 1))
    return ("v-word", kind_of(ty), lit(n))


def word(state, x, kind):
    v = operand(state, x)
    if v[0] != "v-word" or v[1] != kind:
        raise Rejected(f"not a {kind} at {state.pc}")
    return v[2]


def place(state, p):
    base, _, projections = p.fields
    v = operand(state, base)
    if v[0] != "v-ref":
        raise Rejected(f"not a reference at {state.pc}")
    return v, projections


def rvalue(state, e, evs):
    """(value, new facts); appends to `evs` the evidence the checker will use."""
    facts = state.facts
    match e.kind, e.fields:
        case "Operand", (a,):
            return operand(state, a), []
        case "Binary", (op, ty, a, b):
            kind = kind_of(ty)
            x, y = word(state, a, kind), word(state, b, kind)
            if op.kind in ("Eq", "Ne", "Lt"):
                return ("v-flag", ("f-" + op.kind.lower(), x, y)), []
            if op.fields[0].kind != "Strict":
                raise Rejected("only strict arithmetic")
            if op.kind == "Sub":
                evs.append(need(facts, y, x, f"subtraction at {state.pc}"))
                out = ("t-sub", x, y)
                return ("v-word", kind, out), [("fle", add(out, y), x), ("fle", x, add(out, y))]
            out = (add if op.kind == "Add" else mul)(x, y)
            evs.append(need(facts, out, lit(TOP), f"{op.kind} at {state.pc}"))
            return ("v-word", kind, out), []
        case "Cast", (source, target, a):
            return ("v-word", kind_of(target), word(state, a, kind_of(source))), []
        case "Extract", (a, 0, field):
            v = operand(state, a)
            if v[0] != "v-slice":
                raise Rejected("extract of something that is not a slice")
            _, block, offset, length, writable = v
            if field == 0:
                return ("v-ref", block, ("some", offset), writable), []
            return ("v-word", "k-usize", length), []
        case "Load", (p,):
            (_, block, at, _), projections = place(state, p)
            if projections:
                raise Rejected("load of a projected place")
            b = state.blocks[block]
            if b[0] == "b-cell" and at == ("none",):
                return ("v-word", b[1], b[2]), []
            _, array, length, stores = b
            index = at[1]
            evs.append(need(facts, add(index, lit(1)), length, f"load at {state.pc}"))
            out = sel(array, stores, index)
            return ("v-word", "k-u64", out), [("fle", out, lit(TOP))]
        case "AddressOf", (p,):
            (_, block, at, writable), projections = place(state, p)
            (further,) = projections
            index = word(state, further.fields[0], "k-usize")
            _, _, length, _ = state.blocks[block]
            out = add(lit(0) if at == ("none",) else at[1], index)
            evs.append(need(facts, out, length, f"address at {state.pc}"))
            return ("v-ref", block, ("some", out), writable), []
    raise Rejected(f"rvalue outside the fragment: {e.kind}")


def stores_text(entries):
    return ("s-nil",) if not entries else ("s-cons", *entries)


def step(state, ins, evs):
    match ins:
        case ("Assign", dst, e):
            v, facts = rvalue(state, e, evs)
            slots = list(state.slots)
            slots[dst] = value(v)
            return state.copy(pc=state.pc + 1, slots=slots, facts=state.facts + facts)
        case ("Store", p, y):
            (_, block, at, writable), projections = place(state, p)
            if projections or not writable:
                raise Rejected("store through a projected or read-only place")
            blocks = list(state.blocks)
            b = blocks[block]
            if b[0] == "b-cell":
                blocks[block] = ("b-cell", b[1], word(state, y, b[1]))
            else:
                _, array, length, stores = b
                new = word(state, y, "k-u64")
                evs.append(need(state.facts, add(at[1], lit(1)), length, f"store at {state.pc}"))
                blocks[block] = ("b-array", array, length, ("s-cons", at[1], new, stores))
            return state.copy(pc=state.pc + 1, blocks=blocks)
        case ("goto", [target]):
            return state.copy(pc=target)
    raise Rejected(f"instruction outside the fragment: {ins[0]}")


def taken(formula, way):
    """`taken-facts` of src/Cert.antt."""
    tag = formula[0]
    if tag == "f-lit":
        return [] if formula[1] == way else [("fle", lit(1), lit(0))]
    if tag == "f-var":
        return []
    _, a, b = formula
    if tag == "f-lt":
        return [("fle", add(a, lit(1)), b)] if way else [("fle", b, a)]
    both = [("fle", a, b), ("fle", b, a)]
    differ = [("fne", a, b)]
    return (both if way else differ) if tag == "f-eq" else (differ if way else both)


# ------------------------------------------------------------ substitution

def substitute(x, words, flags):
    if x[0] == "t-var":
        return words[x[1]]
    if x[0] == "f-var":
        return flags[x[1]]
    return tuple(substitute(y, words, flags) if isinstance(y, tuple) else y for y in x)


class Program:
    def __init__(self, name, function, cuts, domains):
        """`cuts[j]` is (State, instance), where `instance(state)` gives the
        terms and formulas for the cut's variables. `domains[j]` is what
        symbolic.py needs to explore from cut j."""
        self.name, self.cuts, self.domains = name, cuts, domains
        ident = model.BY_NAME[function]
        self.code = model.fresh_machine().code[ident]
        self.function = function

    def cut_index(self, pc):
        return next((j for j, (s, _) in enumerate(self.cuts) if s.pc == pc and j > 0), None)

    def tree(self, state, evs, steps, started, trace, feasible, stats):
        while True:
            pc = state.pc
            target = self.cut_index(pc)
            if started and target is not None:
                stats["leaves"].add(trace)
                return self.arrive(state, evs, steps, target, stats)
            ins = self.code[pc]
            if ins[0] == "Return":
                stats["leaves"].add(trace)
                return ("t-ret", steps, evidence(evs), operand(state, ins[1]), state.blocks)
            if ins[0] == "branch":
                _, test, arms, other = ins
                flag = operand(state, test)[1]
                out = []
                for way, goto in ((True, arms[1]), (False, other[0])):
                    facts = state.facts + taken(flag, way)
                    here = trace + ((pc, way),)
                    if any(path[:len(here)] == here for path in feasible):
                        stats["live"] += 1
                        child = state.copy(pc=goto, facts=facts)
                        out.append(("a-live", self.tree(child, [], 0, True, here, feasible, stats)))
                    else:
                        proof = refute(facts)
                        if proof is None:
                            raise Rejected(f"arm {way} of {pc} looks infeasible but has no evidence")
                        stats["dead"] += 1
                        out.append(("a-dead", proof))
                return ("t-split", steps, evidence(evs), *out)
            state = step(state, ins, evs)
            steps, started = steps + 1, True

    def arrive(self, state, evs, steps, j, stats):
        cut, instance = self.cuts[j]
        words, flags = instance(state)
        proofs = []
        for fact in cut.facts:
            _, a, b = fact
            proofs.append(need(state.facts, substitute(a, words, flags),
                               substitute(b, words, flags), f"fact of cut {j}"))
        for i, (want, have) in enumerate(zip(cut.slots, state.slots)):
            if want is not None and want[0] == "sl-any":
                continue
            if (want is None) != (have is None) or \
                    want is not None and substitute(want, words, flags) != have:
                raise Rejected(f"slot {i} does not match cut {j}: {have}")
        subst = f"(record {{ vars = {show(words)}; bools = {show(flags)} }})"
        return ("t-cut", steps, evidence(evs), j, subst, evidence(proofs).replace("[ [", "[ ["))

    def segments(self):
        out, report = [], []
        for j, (cut, _) in enumerate(self.cuts):
            registers, memory, domain = self.domains[j]
            stop = next((c.pc for c, _ in self.cuts[1:]), -1)
            found = list(symbolic.paths(self.function, cut.pc, stop, registers, memory, *domain))
            feasible = {state.trace for state in found}
            stats = {"live": 0, "dead": 0, "leaves": set()}
            tree = self.tree(cut.copy(), [], 0, False, (), feasible, stats)
            if stats["leaves"] != feasible:
                raise Rejected(f"segment {j}: the certificate's paths are not symbolic.py's")
            out.append((cut, tree))
            report.append((len(feasible), stats["dead"]))
        return out, report


def tree_text(node, depth):
    pad = "  " * depth
    if node[0] == "t-ret":
        _, n, evs, claim, blocks = node
        return f"(t-ret {n} {evs}\n{pad}  {show(claim)} {show(blocks)})"
    if node[0] == "t-cut":
        _, n, evs, j, subst, proofs = node
        return f"(t-cut {n} {evs} {j}\n{pad}  {subst}\n{pad}  {proofs})"
    _, n, evs, one, two = node
    arms = []
    for arm in (one, two):
        if arm[0] == "a-live":
            arms.append(f"(a-live\n{pad}    {tree_text(arm[1], depth + 2)})")
        else:
            arms.append(f"(a-dead {show(arm[1])})")
    return f"(t-split {n} {evs}\n{pad}  {arms[0]}\n{pad}  {arms[1]})"


def code_literal(module):
    text = (BASE / f"instrtable/src/Fn/{module}.antt").read_text()
    body = re.search(r"\n    code = (\[ instr .*\]) \}\s*$", text, re.S)
    return body.group(1)


def render(program, module, title):
    segments, report = program.segments()
    code = code_literal(module)
    words = set(re.findall(r"[a-z][a-z0-9-]*", code))
    used = [w for w in ("assign", "store", "branch", "goto", "return-op") if w in words]
    wire = [w for w in ("num", "con", "seq", "at", "absent", "present", "nnil") if w in words]
    function = "fn-" + program.function.replace("::", "-")
    lines = [
        f"-- GENERATED by ../../witness.py. Do not edit.",
        f"-- {title}",
        f"from InstrTable.Wire use {', '.join(wire)}",
    ]
    if "ns" in words:
        lines.append("from InstrTable.Terms use ns")
    lines += [
        f"from InstrTable.Lower use Instr, instr, {', '.join(used)}",
        f"from InstrTable.Fn.{module} use {function}",
    ]
    body = []
    for j, (cut, tree) in enumerate(segments):
        body += [
            "",
            f"abbrev pub cut-{j} : SState",
            f"cut-{j} =\n    {cut.text()}",
            "",
            f"abbrev pub tree-{j} : Tree",
            f"tree-{j} =\n    {tree_text(tree, 2)[1:-1]}",
        ]
    listed = ", ".join(f"record {{ cut = cut-{j}; tree = tree-{j} }}" for j in range(len(segments)))
    body += [
        "",
        "abbrev pub program : List Segment",
        f"program = [ {listed} ]",
        "",
        "-- the code this certificate is about",
        "abbrev pub code : List Instr",
        f"code = {code}",
        "",
        "-- The replay: the kernel runs the checker on the data above.",
        f"pub replayed : certified code {function} program ≡ true",
        "replayed = refl",
    ]
    text = "\n".join(body)
    names = set(re.findall(r"(?<![a-z0-9-])[a-zA-Z][a-zA-Z0-9-]*", text))
    imports = {
        "SegCert.Linear": ["t-var", "t-lit", "t-add", "t-sub", "t-mul", "t-sel", "s-nil", "s-cons"],
        "SegCert.Facts": ["fle", "fne", "r-false", "r-ne"],
        "SegCert.State": ["f-lit", "f-var", "f-lt", "f-eq", "f-ne", "v-flag", "v-word", "v-ref",
                          "v-slice", "sl-none", "sl-val", "sl-any", "b-cell", "b-array", "SState",
                          "state"],
        "SegCert.Cert": ["Tree", "t-ret", "t-cut", "t-split", "a-live", "a-dead", "Segment",
                         "certified"],
        "MirSem.Value": ["k-u64", "k-usize"],
        "std.Bool": ["true", "false"],
        "std.Option": ["some", "none"],
        "std.List": ["List"],
    }
    for source, wanted in imports.items():
        mine = [w for w in wanted if w in names]
        if source == "std.List":
            mine += ["[]", "◌∷◌"] if "[]" in text + code else ["◌∷◌"]
        if mine:
            lines.append(f"from {source} use {', '.join(mine)}")
    lines.append("from std.Path use ◌≡◌, refl")
    return "\n".join(lines) + text + "\n", report


# ------------------------------------------------------------------- pilots

def charge():
    slots = [value(("v-ref", 0, ("none",), True)), value(("v-word", "k-usize", var(1)))]
    slots += [None] * 15
    start = State(0, slots, [("b-cell", "k-u64", var(0))], [])
    c, amount = z3.Ints("c amount")
    domain = ({0: symbolic.Ptr("cell"), 1: amount}, {"cell": c},
              [0 <= c, c < 2**64, 0 <= amount, amount < 2**64])
    return Program("charge", "emitter::charge", [(start, None)], [domain])


# Variables of the merge cuts.
CAP, OFF, LEN, REGS, TARGET, PC, DST, TAG, VALUE, R, GHOST = map(var, range(11))
STRIDE = add(lit(1), mul(lit(2), REGS))
FROM, TO = mul(STRIDE, PC), mul(STRIDE, TARGET)
MERGE_SLOTS = 51


def merge_entry(extra):
    params = [("v-slice", 0, OFF, LEN, True)]
    params += [("v-word", "k-usize", t) for t in (REGS, TARGET, PC, DST)]
    params += [("v-word", "k-u64", t) for t in (TAG, VALUE)]
    slots = [value(v) for v in params] + [None] * (MERGE_SLOTS - len(params))
    facts = [("fle", add(OFF, LEN), CAP), ("fle", CAP, lit(TOP)),
             ("fle", add(FROM, STRIDE), LEN), ("fle", add(TO, STRIDE), LEN)]
    return State(0, slots, [("b-array", 0, CAP, ("s-nil",))], facts + extra)


def merge_head(entry, fresh, changed, extra):
    """The loop head, `while r < regs`."""
    slots = [("sl-any", i) for i in range(MERGE_SLOTS)]
    slots[:7] = entry.slots[:7]
    for i, v in ((9, ("v-word", "k-usize", FROM)), (10, ("v-word", "k-usize", TO)),
                 (11, ("v-flag", fresh)), (12, ("v-flag", changed)),
                 (13, ("v-word", "k-usize", R))):
        slots[i] = value(v)
    return State(21, slots, entry.blocks, entry.facts[:4] + [("fle", R, REGS)] + extra)


def merge_domain(extra_entry, extra_head, fresh_of):
    cap, off, length, regs, target, pc, dst, tag, val, r, start, to, ghost = z3.Ints(
        "cap off len regs target pc dst tag value r from to ghost")
    facts = z3.Array("facts", z3.IntSort(), z3.IntSort())
    words = [cap, off, length, regs, target, pc, dst, tag, val]
    base = [0 <= x for x in words] + [x < 2**64 for x in words] + [off + length <= cap]
    params = {0: (symbolic.Ptr("facts", off), length), 1: regs, 2: target, 3: pc, 4: dst,
              5: tag, 6: val}
    memory = {"facts": facts}
    stride = 1 + 2 * regs
    entry = (params, memory, base + extra_entry(facts, off, stride, target, regs, dst))
    fresh, changed = fresh_of(ghost)
    head_regs = dict(params)
    head_regs.update({9: start, 10: to, 11: fresh, 12: changed, 13: r})
    head = (head_regs, memory, base + [0 <= r, r <= regs, start >= 0, to >= 0,
                                       start + stride <= length, to + stride <= length]
            + extra_head(ghost, regs, dst, fresh, changed))
    return [entry, head]


def merge():
    """Any merge: `fresh` and `changed` are whatever they are."""
    entry = merge_entry([])
    head = merge_head(entry, ("f-var", 0), ("f-var", 1), [])

    def instance(state):
        words = [CAP, OFF, LEN, REGS, TARGET, PC, DST, TAG, VALUE, read(state, 13)[2]]
        return words, [read(state, 11)[1], read(state, 12)[1]]

    domains = merge_domain(
        lambda *_: [], lambda ghost, regs, dst, fresh, changed: [
            z3.Or(fresh == 0, fresh == 1), z3.Or(changed == 0, changed == 1)],
        lambda ghost: (z3.Int("fresh"), z3.Int("changed")))
    return Program("merge", "analysis::merge", [(entry, None), (head, instance)], domains)


def fresh():
    """A first arrival at `target` (its first fact word is 0) by a jump that
    writes no register (`regs <= dst`)."""
    first = sel(0, ("s-nil",), add(OFF, TO))
    entry = merge_entry([("fle", first, lit(0)), ("fle", REGS, DST)])
    flag = ("f-eq", GHOST, lit(0))
    head = merge_head(entry, flag, flag, [("fle", GHOST, lit(0)), ("fle", REGS, DST)])

    def instance(state):
        # Slot 16 holds the word read at `to` on the way in; the loop leaves it alone.
        ghost = read(state, 16)[2] if state.slots[16][0] == "sl-val" else GHOST
        return [CAP, OFF, LEN, REGS, TARGET, PC, DST, TAG, VALUE, read(state, 13)[2], ghost], []

    domains = merge_domain(
        lambda facts, off, stride, target, regs, dst:
            [z3.Select(facts, off + stride * target) == 0, regs <= dst],
        lambda ghost, regs, dst, fresh, changed: [ghost == 0, regs <= dst],
        lambda ghost: (z3.If(ghost == 0, 1, 0), z3.If(ghost == 0, 1, 0)))
    return Program("fresh", "analysis::merge", [(entry, None), (head, instance)], domains)


PILOTS = [
    (charge, "Charge", "EmitterCharge", "emitter::charge, the whole function."),
    (merge, "Merge", "AnalysisMerge", "analysis::merge: entry and one loop iteration."),
    (fresh, "Fresh", "AnalysisMerge", "analysis::merge on a fresh jump: the other paths are refuted."),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stale = []
    for build, name, module, title in PILOTS:
        text, report = render(build(), module, title)
        path = HERE / f"src/Pilot/{name}Cert.antt"
        print(f"{name}: (live paths, refuted arms) per segment {report}; {len(text.encode())} bytes")
        if args.check:
            if not path.exists() or path.read_text() != text:
                stale.append(path.name)
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
    if stale:
        sys.exit(f"stale: {stale}")


if __name__ == "__main__":
    main()
