#!/usr/bin/env python3
"""Hold the pilots' theorems to `Machine`, the repository's own executor.

For each concrete call `Machine` runs the pinned routine; this module records
the number of instructions, the result or the failure and every memory word.
A generated AnTT module then states, for the same call:

* running that many steps of `MirSem` gives `Machine`'s result and memory, and
  the machine is still running one step short of it (computation alone);
* for charge, the certificate's theorem instantiated at these arguments is that
  same statement;
* for a fresh jump, the run that `fresh-returns` exhibits ends as `Machine`'s
  does, returning `true` with the same memory (a run ends only one way). The
  theorem's own step count is not compared;
* for a call that breaks the premises of `merge-safe`, the machine faults as
  `Machine` does.

Every reachable instruction of both routines must be executed by some case. Both stock
kernels replay the module. No solver is used.

    python3 -B differential.py
"""
import random
import sys
import tempfile
import time
from pathlib import Path

from project import antt, antt_core, audited, make_project

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "mirsem"))
import model  # noqa: E402
from model import machine  # noqa: E402

TOP = 2**64 - 1
CHARGE, MERGE = "emitter::charge", "analysis::merge"
FAILURES = {
    "strict arithmetic overflow": "faulted (trap overflow)",
    "one-past load": "faulted (refuse (memory-fault m-one-past))",
}


def execute(name, cells, arguments):
    """Run `Machine`; (executed pcs, result or failure text)."""
    engine = model.fresh_machine()
    made = [machine.Cell(value, False) for value in cells]
    ident = model.BY_NAME[name]
    log = []
    engine.code[ident] = model.Traced(ident, engine.code[ident], log)
    engine.remaining = 100000
    try:
        result, failure = engine.call(ident, arguments(made), ()), None
    except Exception as error:
        result, failure = None, str(error)
    return [pc for _, pc in log], result, failure, [cell.value for cell in made]


def listing(items):
    return "[ " + ", ".join(items) + " ]" if items else "[]"


def boolean(x):
    return "true" if x else "false"


def scalar(w):
    return f"(block true false (some (v-int k-u64 {w})))"


def array(words):
    return f"(words-block {listing(list(map(str, words)))})"


def tuple_proof(words):
    out = "tt"
    for _ in words:
        out = f"(omega, {out})"
    return out


def claims(tag, start, steps, end):
    return [
        f"pub {tag} : after heap-memory producer-table {steps} ({start})\n    ≡ {end}\n{tag} = refl",
        f"pub {tag}-pending : still-running (after heap-memory producer-table {steps - 1} ({start})) ≡ true\n"
        f"{tag}-pending = refl",
    ]


# ----------------------------------------------------------------- charge

def charge_cases():
    values = [(0, 0), (10, 3), (3, 3), (3, 4), (0, 1), (5, TOP), (TOP, TOP), (TOP, 1), (TOP - 1, TOP)]
    rng = random.Random(132)
    values += [(rng.randrange(TOP), rng.randrange(TOP)) for _ in range(5)]
    for n, (c, amount) in enumerate(values):
        yield n, c, amount, n % 3 == 1


def charge_case(n, c, amount, framed, covered):
    pre, post = ([11], [12]) if framed else ([], [])
    trace, result, failure, cells = execute(
        CHARGE, [*pre, c, *post], lambda made: (machine.Pointer(made[len(pre)]), amount))
    assert failure is None, failure
    covered.update(trace)
    paid = amount <= c
    assert bool(result) == paid and cells[len(pre)] == (c - amount if paid else c)
    at = len(pre)

    def memory(values):
        return f"(memory-of {listing([scalar(v) for v in values])} [])"

    start = (f"running (config {memory([*pre, c, *post])} "
             f"(charge-start (pointer-to {at} none [] true) {amount} 0) [])")
    end = f"finished (v-bool {boolean(result)}) {memory(cells)}"
    out = claims(f"charge-{n}", start, len(trace), end)
    theorem = "charge-paid" if paid else "charge-refused"
    premise = "(omega)"
    out.append(
        f"pub charge-{n}-theorem : after heap-memory producer-table {len(trace)} ({start})\n    ≡ {end}\n"
        f"charge-{n}-theorem =\n    {theorem} {listing([scalar(v) for v in pre])} "
        f"{listing([scalar(v) for v in post])} [] [] 0 {c} {amount} {premise} {premise} {premise}")
    return out


# ------------------------------------------------------------------ merge

def merge_inputs():
    """Calls that satisfy the premises; the second group are fresh jumps."""
    rng = random.Random(132)
    for n in range(48):
        fresh = n >= 32
        regs = rng.choice([0, 1, 1, 2, 2, 3])
        stride = 1 + 2 * regs
        pc, target = rng.randrange(3), rng.randrange(3)
        length = stride * (max(pc, target) + 1) + rng.randrange(3)
        off = rng.choice([0, 0, 1, 3])
        cap = off + length + rng.randrange(2)
        words = [rng.choice([0, 0, 1, 1, 2, 7]) for _ in range(cap)]
        dst = regs + rng.randrange(2) if fresh else rng.randrange(regs + 2)
        if fresh:
            words[off + stride * target] = 0
        tag, value = rng.choice([0, 1, 2]), rng.choice([0, 1, 7, TOP])
        yield n, fresh, (cap, off, length, regs, target, pc, dst, tag, value), words, n % 5 == 2
    # A revisited target (word 0 of its row is set) whose register entry is a
    # nonzero tag: equal value, other value, and an incoming tag of zero.
    # Rows are a reached word, then (tag, value) per register.
    source = [1, 2, 7]
    for n, kept in enumerate([[1, 2, 7], [1, 2, 9], [1, 0, 7]], start=48):
        yield n, False, (6, 0, 6, 1, 1, 0, 1, 2, 7), source + kept, False


def run_merge(args, words, pre, post):
    cap, off, length, regs, target, pc, dst, tag, value = args
    return execute(
        MERGE, [*pre, tuple(words), *post],
        lambda made: (machine.Product(0, (machine.Pointer(made[len(pre)], off), length)),
                      regs, target, pc, dst, tag, value))


def merge_memory(pre, post, words):
    return (f"(merge-memory {listing([scalar(v) for v in pre])} {listing([scalar(v) for v in post])} [] "
            f"{listing(list(map(str, words)))})")


def merge_start(args, pre, post, words):
    cap, off, length, regs, target, pc, dst, tag, value = args
    return (f"running (config {merge_memory(pre, post, words)} "
            f"(merge-start {len(pre)} {off} {length} {regs} {target} {pc} {dst} {tag} {value} 0) [])")


def merge_case(n, fresh, args, words, framed, covered):
    cap, off, length, regs, target, pc, dst, tag, value = args
    pre, post = ([11], [12]) if framed else ([], [])
    trace, result, failure, cells = run_merge(args, words, pre, post)
    assert failure is None, (n, failure)
    covered.update(trace)
    after = list(cells[len(pre)])
    start = merge_start(args, pre, post, words)
    end = f"finished (v-bool {boolean(result)}) {merge_memory(pre, post, after)}"
    steps = len(trace)
    out = claims(f"merge-{n}", start, steps, end)
    listed = listing(list(map(str, words)))
    call = f"call-{n}"
    fields = [f"held = refl", f"words-u64 = {tuple_proof(words)}"] + [
        f"{name} = omega" for name in ("slice", "cap-u64", "row-pc", "row-target", "regs-u64",
                                       "target-u64", "pc-u64", "dst-u64", "tag-u64", "value-u64")]
    out.append(f"abbrev pub {call} : Call {' '.join(map(str, args))} {listed}\n"
               f"{call} = record {{ {'; '.join(fields)} }}")
    surround = f"{listing([scalar(v) for v in pre])} {listing([scalar(v) for v in post])} [] 0 {call}"
    applied = f"{' '.join(map(str, args))} {listed} {surround}"
    out.append(f"pub merge-{n}-safe : faulted-next (after heap-memory producer-table {steps} ({start})) ≡ false\n"
               f"merge-{n}-safe = merge-safe {applied} {steps}")
    if fresh:
        assert result and dst >= regs, (n, result)
        ends = f"(fresh-returns {applied} refl (omega))"
        out.append(f"pub merge-{n}-theorem : ended (v-bool true) {ends}.1\n    ≡ {end}\n"
                   f"merge-{n}-theorem = same-end ({start}) {ends}.0 {steps} _ _ _ _ {ends}.2 merge-{n}")
    return out


def broken_cases():
    """(tag, arguments, words): a premise of `merge-safe` does not hold."""
    yield "short-row", (4, 0, 4, 2, 0, 0, 0, 1, 1), [0, 0, 0, 0]
    yield "far-pc", (6, 0, 6, 1, 0, 2, 0, 1, 1), [0] * 6
    yield "slice-past-array", (2, 1, 9, 1, 0, 0, 0, 1, 1), [0, 0]


def broken_case(tag, args, words):
    trace, result, failure, _ = run_merge(args, words, [], [])
    assert failure in FAILURES, (tag, failure, result)
    cap, off, length, regs, target, pc = args[:6]
    stride = 1 + 2 * regs
    assert not (off + length <= cap and stride * max(pc, target) + stride <= length)
    start = merge_start(args, [], [], words)
    steps = len(trace)
    return [
        f"pub broken-{tag} : after heap-memory producer-table {steps} ({start})\n    ≡ {FAILURES[failure]}\n"
        f"broken-{tag} = refl",
        f"pub broken-{tag}-pending : still-running (after heap-memory producer-table {steps - 1} ({start})) ≡ true\n"
        f"broken-{tag}-pending = refl",
    ]


PRELUDE = """from InstrTable.Table use producer-table
from Prim.Native.Nat use ℕ, zero, suc, ◌+◌
from std.Bool use Bool, true, false
from std.List use [], ◌∷◌
from std.Option use some, none
from std.Path use ◌≡◌, refl, sym, ap, ◌∙◌
from MirSem.Value use Value
from MirSem.Value use v-bool, v-int, v-array, k-u64
from MirSem.Fault use trap, refuse, overflow, memory-fault
from Heap.Model use m-one-past
from MirSem.Step use Next, config, running, finished, faulted
from Heap.Model use Ptr, Mem, Block, block, pointer-to, memory-of, heap-memory
from CoreCalls.Exec use after, after-add
from CoreCalls.Charge use charge-start
from SegCert.State use words-of
from SegCert.Replay use faulted-next
from SegCert.Pilot.Charge use charge-paid, charge-refused
from SegCert.Pilot.Merge use merge-start, merge-memory, Call, merge-safe, fresh-returns

-- A run ends at most one way.
stays : (n : ℕ) (v : Value Ptr) (m : Mem) →
    after heap-memory producer-table n (finished v m) ≡ finished v m
stays zero v m = refl
stays (suc n) v m = refl

same-end : (x : Next Ptr Mem) (j k : ℕ) (v w : Value Ptr) (m m' : Mem) →
    after heap-memory producer-table j x ≡ finished v m →
    after heap-memory producer-table k x ≡ finished w m' →
    finished v m ≡ finished w m'
same-end x j k v w m m' one two =
    let swap : j + k ≡ k + j = omega in
    sym (stays k v m) ∙ ap (after heap-memory producer-table k) (sym one) ∙
    sym (after-add heap-memory producer-table j k x) ∙ ap (λ n. after heap-memory producer-table n x) swap ∙
    after-add heap-memory producer-table k j x ∙ ap (after heap-memory producer-table j) two ∙ stays j w m'

abbrev ended : Value Ptr → Mem → Next Ptr Mem
ended v m = finished v m

abbrev still-running : Next Ptr Mem → Bool
still-running (running c) = true
still-running (finished v m) = false
still-running (faulted e) = false

abbrev words-block : std.List.List ℕ → Block
words-block xs = block true false (some (v-array (words-of xs)))
"""


def generate():
    covered = {CHARGE: set(), MERGE: set()}
    out, counts = [], {}
    charges = list(charge_cases())
    for case in charges:
        out += charge_case(*case, covered[CHARGE])
    merges = list(merge_inputs())
    for case in merges:
        out += merge_case(*case, covered[MERGE])
    for case in broken_cases():
        out += broken_case(*case)
    for name in (CHARGE, MERGE):
        code = model.fresh_machine().code[model.BY_NAME[name]]
        missed = set(range(len(code))) - covered[name]
        # charge's instruction 5 follows a return and no branch targets it.
        assert missed == ({5} if name == CHARGE else set()), f"{name}: no case executes {sorted(missed)}"
        counts[name] = len(code)
    names = [block.split()[1] for block in out if block.startswith("pub ")]
    summary = (f"{len(charges)} charge calls, {len(merges)} merge calls "
               f"({sum(c[1] for c in merges)} fresh jumps), {len(list(broken_cases()))} faulting calls; "
               f"every reachable instruction executed (of {counts[CHARGE]} and {counts[MERGE]})")
    return PRELUDE + "\n" + "\n\n".join(out) + "\n", names, summary


def main():
    text, names, summary = generate()
    print(summary)
    with tempfile.TemporaryDirectory() as work:
        project = make_project(Path(work) / "cases", {"Runs": text})
        cache = Path(work) / "cache"
        start = time.time()
        build = antt(project, cache)
        if build.returncode or " 0 rejected, 0 with holes" not in build.stdout:
            sys.exit(build.stdout[-8000:] + "\nFAIL antt check of the cases")
        print(f"antt check: {len(names)} claims admitted, {time.time() - start:.1f} s")
        report = antt_core(cache, [f"Cases.Runs.{n}" for n in names])
        if not audited(report, len(names)):
            sys.exit(report.stdout[-4000:] + "\nFAIL antt-core replay")
    print(f"PASS Machine, MirSem and the pilot theorems agree; {len(names)} claims replayed in both kernels")


if __name__ == "__main__":
    main()
