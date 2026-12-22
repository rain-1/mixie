"""Translate normalized Mixie equations and a candidate invariant to AnTT data."""
import re

OPS = {"+": "plus", "-": "minus", "*": "times", "<": "below", "=": "equal",
       "max": "larger", "min": "smaller"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sequence(items):
    return "[ " + ",\n    ".join(items) + " ]"


def literal(v):
    if type(v) is bool:
        return "(flag true)" if v else "(flag false)"
    require(type(v) is int and -(2**63) <= v < 2**63, "expected signed integer literal")
    return f"(neg {-v})" if v < 0 else f"(pos {v})"


def index(n):
    require(type(n) is int and 0 <= n < 256, "invalid suffix offset")
    return n


class Equations:
    def __init__(self, equations):
        self.ids = {tuple(key): i for i, (key, _) in enumerate(equations)}
        require(len(self.ids) == len(equations) > 0, "missing or duplicate equation")
        self.table = [expr for _, expr in equations]
        self.order = []
        active = set()

        # Key numbers are stable. Only same-list calls impose an order on
        # the equations. Calls on smaller suffixes may be mutually recursive.
        def visit(i):
            if i in self.order:
                return
            require(i not in active, "same-list recursion")
            active.add(i)
            for key, offset in self.dependencies(self.table[i]):
                if offset == 0:
                    visit(self.ids[tuple(key)])
            active.remove(i)
            self.order.append(i)

        for i in range(len(self.table)):
            visit(i)

    def dependencies(self, e):
        if isinstance(e, list):
            if e[0] == "call":
                yield e[1], e[2]
            else:
                for sub in e[1:]:
                    yield from self.dependencies(sub)

    def expr(self, e, dest=None):
        # The highest scratch register depends on right nesting, not the
        # number of terms. Each staged result owns its destination thereafter.
        if dest is not None:
            require(dest < 64, "Words register budget exceeded")
            self.locals = max(self.locals, dest - 4)
            if e == "item":
                return "(read item)"
            if isinstance(e, str) and re.fullmatch("s[0-9]+", e):
                i = int(e[1:])
                require(i < self.size, "unknown slot")
                return f"(read (slot {i}))"
        if not isinstance(e, list):
            return f"(lit {literal(e)})"
        match e:
            case ["if", t, a, b]:
                args = " ".join(self.expr(x, dest) for x in (t, a, b))
                return f"(mux {args})"
            case [op, a, b] if op in OPS:
                rhs = self.expr(b, None if dest is None else dest + 1)
                return f"(bin {OPS[op]} {self.expr(a, dest)} {rhs})"
            case ["call", key, n] if dest is None:
                return f"(read (ask {self.ids[tuple(key)]} {index(n)}))"
            case [op, n] if dest is None and op in ("head", "empty", "present"):
                return f"(read ({op} {index(n)}))"
        raise ValueError(f"unsupported expression {e}")

    def equations(self):
        return sequence(f"({i}, {self.expr(self.table[i])})" for i in reversed(self.order))


class Certificate(Equations):
    def __init__(self, data):
        self.mode, _, equations, self.rows, self.seed, self.updates, _ = data
        super().__init__(equations)
        self.size = len(self.seed)
        self.locals = 0
        require(len(self.updates) == len(self.rows) == self.size > 0, "inconsistent state")

    def render(self):
        table = self.equations()
        rows = sequence(map(self.expr, self.rows))
        seed = sequence(map(literal, self.seed))
        updates = sequence(self.expr(e, 7 + self.size + i) for i, e in enumerate(self.updates))
        return f"""abbrev pub equations : Table
equations = {table}

abbrev pub observations : List Expr
observations = {rows}

abbrev pub plan : Plan
plan = record {{
  seed = {seed};
  updates = {updates};
}}
""" + (DISCOVERY if self.mode == "recurrence" else "") + THEOREMS


DISCOVERY = """
pub discovered : Rec.discover equations ≡ plan
discovered = refl

pub basis-ok : Rec.observations equations ≡ observations
basis-ok = refl
"""

IMPORTS = """use Mixer.Recurrence as Rec
from Mixer.Summary use
    Expr, Invariant, Ops, Plan, Table, ask, below, bin, empty, equal, flag, get, head,
    history, item, larger, lit, minus, mux, neg, number, observe, plus, pos, present, read, run,
    slot, smaller, times, value, verified
from Mixer.SummaryNumbers use exact-integers, words64
use Mixer.Phases as Ph
use Mixer.PhaseCost as Cost
use Mixer.TransferOptimize as Mix
from Mixer.SummaryWords use approved, fits-schedule, module-of, staged-module
from Prim.Native.Nat use ℕ, ◌≤◌
from native.Int use computes, ℤ
from std.Bool use false
"""

THEOREMS = """
abbrev root : {A : Type 0} (m : Ops A) (xs : List A)
    → get (number (m.positive 0)) (observe m equations observations xs) 0 ≡ history m equations xs 0 0
root m [] = refl
root m (x ∷ xs) = refl

pub checked-plan : {A : Type 0} (m : Ops A)
    → map (value m) plan.seed ≡ observe m equations observations []
    → Invariant m equations observations plan
checked-plan m h = record { base = h; push = λ x xs. refl; root = root m }

pub seed-ok : map (value exact-integers) plan.seed ≡ observe exact-integers equations observations []
unfolding computes
seed-ok = refl

pub dp : (xs : List ℤ) → run exact-integers plan xs ≡ history exact-integers equations xs 0 0
dp = verified exact-integers equations observations plan (checked-plan exact-integers seed-ok)

pub dp64 : (xs : List ℕ) → run words64 plan xs ≡ history words64 equations xs 0 0
dp64 = verified words64 equations observations plan (checked-plan words64 refl)

pub safe-layout : approved plan ≡ true
safe-layout = refl

abbrev pub phases : Ph.Schedule
phases = Mix.optimize plan 3

pub schedule-ok : Ph.Safe plan (Mix.analyze plan 3)
schedule-ok = Mix.analyzed plan 3

pub layout-ok : fits-schedule plan phases ≡ true
layout-ok = refl

pub accelerated : (xs : List ℤ)
    → Ph.answer exact-integers plan phases xs ≡ history exact-integers equations xs 0 0
accelerated xs = Mix.optimized exact-integers plan 3 xs ∙ dp xs

pub accelerated64 : (xs : List ℕ)
    → Ph.answer words64 plan phases xs ≡ history words64 equations xs 0 0
accelerated64 xs = Mix.optimized words64 plan 3 xs ∙ dp64 xs

pub no-extra-tests : (xs : List ℕ)
    → Cost.tests words64 plan phases xs ≤ Cost.tests words64 plan (Ph.steady plan) xs
no-extra-tests = Mix.no-more words64 plan 3

abbrev pub costs : List ℕ
costs = Ph.count plan.updates ∷ Ph.sites phases

abbrev program : Pipeline.Module
program = staged-module plan phases

abbrev input : List Function
input = Pipeline.original program

abbrev pub baseline : List Body
baseline = Pipeline.bodies (module-of plan)

abbrev pub bodies : List Body
bodies = Pipeline.bodies program
"""
