#!/usr/bin/env python3
"""Negative controls: what `antt` and `antt-core` must refuse.

* false statements about real `Machine` runs: a wrong return value, a length or
  offset off by one, swapped pointers, a missing carry, an access that does not
  trap, a stale read after a call, one tick of fuel too few or too many;
* a summary applied to arguments its premises exclude, and a `Summary` built
  for an output the routine does not produce (there is no trusted summary);
* a caller local that moved or was clobbered across a call, both on a real
  nested call and through the general `call-returns` theorem;
* wrong statements in the package (source mutants), each refused by name;
* a wrong instruction in a linked `core::` body, refused at its summary;
* tampered core text, refused by both stock kernels.

Every false statement has a true twin that is admitted and replayed.

    python3 -B controls.py [--work DIR]
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

from project import HERE, antt, antt_core, audited, make_project
import differential as diff

BOOTSTRAP = HERE.parent
REFUSAL = re.compile(r"^src/(\w+)\.antt:\d+:\d+: (\w+): (?:in `([^`]+)`|.*\(in `([^`]+)`\))", re.M)


def fail(message, output=""):
    sys.exit(output[-6000:] + "\nFAIL " + message)


def accepted(build):
    lines = [l for l in build.stdout.splitlines() if "checked together" in l]
    return (build.returncode == 0 and "warning:" not in build.stdout
            and bool(lines) and " 0 not," in lines[-1])


def refusals(build):
    """(module, declaration) -> kind, for declarations refused on their own account."""
    return {(m, a or b): kind for m, kind, a, b in REFUSAL.findall(build.stdout)
            if kind not in ("DependsOnUnadmitted", "note", "warning")}


def mkdir(path):
    path.mkdir()
    return path


def name_of(tag):
    return re.sub(r"\W", "_", tag)


def sub(text, old, new, where):
    if old not in text:
        fail(f"{where}: {old!r} does not occur")
    return text.replace(old, new, 1)


# ------------------------------------------------------------ false statements

LOCALS = """
abbrev pub nth : ℕ → List (Option (Value Ptr)) → Option (Option (Value Ptr))
nth _ [] = none
nth zero (x ∷ xs) = some x
nth (suc k) (x ∷ xs) = nth k xs

abbrev pub local : ℕ → Next Ptr Mem → Option (Option (Value Ptr))
local j (running c) = nth j c.frame.slots
local j _ = none

abbrev pub resume : Next Ptr Mem → Option ℕ
resume (running c) = some c.frame.pc
resume _ = none

abbrev pub frames : List (Frame Ptr) → ℕ
frames [] = 0
frames (x ∷ xs) = suc (frames xs)

abbrev pub depth : Next Ptr Mem → Option ℕ
depth (running c) = some (frames c.stack)
depth _ = none
"""


class Run:
    """One differential case, taken apart."""

    def __init__(self, tag, case, theorems, starts):
        self.tag, self.case = tag, case
        _, function, entry, theorem, specs, shape, extra = case
        self.text, _, self.steps, self.failure, _, _ = diff.module(
            tag, function, entry, theorem, specs, shape, extra, theorems, starts)
        self.preamble = self.text[:self.text.index("\npub entered")]
        line = self.claim("observed")
        self.initial, self.out = line.split(" ≡ ", 1)
        self.initial = self.initial.split(f"go {self.steps} ", 1)[1]
        self.proof = re.search(r"^summarized = (.*)$", self.text, re.M).group(1)
        self.before = diff.observe(function, specs, 1)[2]
        if f"(running (config {self.before} " not in self.initial:
            fail(f"{tag}: the initial memory is not the one in the claim")

    def claim(self, name):
        return re.search(rf"^pub {name} : (.*)\n{name} = ", self.text, re.M).group(1)


def statement(preamble, name, kind, proof):
    # A false statement may name what the true case did not import; bring in
    # every name of those modules, and let `prune` drop what goes unused.
    for line in diff.PRELUDE.splitlines():
        module = line.split(" use ")[0]
        if module in ("from MirSem.Value", "from MirSem.Fault", "from MirSem.Step", "from Heap.Model",
                      "from CoreCalls.Prelude", "from std.Bool"):
            def union(match):
                have = match[1].split(", ")
                return f"{module} use " + ", ".join(dict.fromkeys(have + line.split(" use ")[1].split(", ")))

            preamble, found = re.subn(rf"^{re.escape(module)} use (.*)$", union, preamble, count=1, flags=re.M)
            if not found:
                preamble = preamble.replace("from std.Path", f"{line}\nfrom std.Path", 1)
    text = diff.witness.prune(f"{preamble}\n\npub {name} : {kind}\n{name} = {proof}\n")
    body = "\n".join(l for l in text.splitlines() if not l.startswith("from "))
    # `prune` keeps the list constructor for a file whose only list is empty.
    if "∷" not in body and not re.search(r"\[ (?!\])", body):
        text = text.replace(", ◌∷◌", "")
    return text


def false_statements():
    """(group, label, module text of the false statement, module text of its twin)."""
    theorems, starts = diff.package()
    cases = {c[0]: c for c in diff.cases()}
    runs = {}

    def run(tag):
        if tag not in runs:
            runs[tag] = Run(tag, cases[tag], theorems, starts)
        return runs[tag]

    result = []

    def outcome(group, tag, old, new, label=""):
        """The result by computation, and the same through the package theorem."""
        r = run(tag)
        wrong = sub(r.out, old, new, f"{group} {tag}")
        for how, proof in (("run", "refl"), ("theorem", r.proof)):
            kind = f"go {r.steps} {r.initial} ≡ "
            result.append((group, f"{tag}{label} {how}", statement(r.preamble, how, kind + wrong, proof),
                           statement(r.preamble, how, kind + r.out, proof)))

    def swap(group, tag, first, second):
        r = run(tag)
        if first not in r.out or second not in r.out:
            fail(f"{group} {tag}: nothing to swap")
        swapped = r.out.replace(first, "\0", 1).replace(second, first, 1).replace("\0", second, 1)
        outcome(group, tag, r.out, swapped)

    for tag, old, new in (
            ("len-four", "(usize 4)", "(usize 5)"), ("element-first", "(some 0)", "(some 1)"),
            ("overflowing-add-plain", "(v-int k-u64 5)", "(v-int k-u64 6)"),
            ("charge-lowered", "(v-bool true)", "(v-bool false)"),
            ("charge-refused", "(v-bool false)", "(v-bool true)"),
            ("append-stored", "(finished (v-int k-u64 0)", "(finished (v-int k-u64 3)"),
            ("append-full", "(v-int k-u64 3)", "(v-int k-u64 0)"),
            ("range-get-past", "(v-struct 0 vnil)", "(v-struct 1 vnil)"),
            ("range-get-reversed", "(v-struct 0 vnil)", "(v-struct 1 vnil)")):
        outcome("wrong-return-value", tag, old, new)

    for tag, old, new in (
            ("len-offset", "(usize 2)", "(usize 3)"), ("split-at-offset", "(usize 1)", "(usize 2)"),
            ("split-at-mut-middle", "(usize 2)", "(usize 3)"), ("between-middle", "(usize 2)", "(usize 3)"),
            ("range-index-middle", "(usize 2)", "(usize 1)"), ("from-index-middle", "(usize 3)", "(usize 4)"),
            ("to-index-middle", "(usize 1)", "(usize 2)"), ("mut-from-index-middle", "(usize 3)", "(usize 2)"),
            ("mut-to-index-middle", "(usize 1)", "(usize 0)"), ("to-mut-middle", "(usize 2)", "(usize 3)"),
            ("from-mut-middle", "(usize 2)", "(usize 1)"), ("from-get-middle", "(usize 2)", "(usize 3)"),
            ("to-get-middle", "(usize 2)", "(usize 1)"), ("range-get-middle", "(usize 2)", "(usize 3)"),
            ("mut-from-get-middle", "(usize 2)", "(usize 3)"), ("mut-to-get-middle", "(usize 2)", "(usize 1)")):
        outcome("off-by-one-length", tag, old, new)

    for tag, old, new in (
            ("element-offset", "(some 3)", "(some 2)"), ("split-at-offset", "(some 2)", "(some 3)"),
            ("split-at-mut-middle", "(some 2)", "(some 1)"), ("between-middle", "(some 1)", "(some 2)"),
            ("range-index-middle", "(some 1)", "(some 0)"), ("from-index-middle", "(some 1)", "(some 2)"),
            ("to-index-middle", "(ptr 0 none false)", "(ptr 0 (some 1) false)"),
            ("mut-from-index-middle", "(some 1)", "(some 2)"),
            ("mut-to-index-middle", "(ptr 0 none true)", "(ptr 0 (some 1) true)"),
            ("to-mut-middle", "(ptr 0 none true)", "(ptr 0 (some 1) true)"),
            ("from-mut-middle", "(some 2)", "(some 1)"), ("from-get-middle", "(some 2)", "(some 3)"),
            ("to-get-middle", "(ptr 0 none false)", "(ptr 0 (some 1) false)"),
            ("range-get-middle", "(some 1)", "(some 2)"), ("mut-from-get-middle", "(some 2)", "(some 1)"),
            ("mut-to-get-middle", "(ptr 0 none true)", "(ptr 0 (some 1) true)")):
        outcome("off-by-one-offset", tag, old, new)

    swap("swapped-pointers", "split-at-offset", "(ptr 0 (some 1) false)", "(ptr 0 (some 2) false)")
    swap("swapped-pointers", "split-at-mut-middle", "(ptr 0 none true)", "(ptr 0 (some 2) true)")
    swap("swapped-pointers", "append-stored", "(block true false (some (v-int k-u64 4)))",
         "(block true false (some (usize 1)))")

    outcome("missing-carry", "overflowing-add-carry-flag", "(v-bool true)", "(v-bool false)")
    outcome("missing-carry", "overflowing-add-carry-max-flag", "(v-bool true)", "(v-bool false)")
    outcome("missing-carry", "overflowing-add-plain-flag", "(v-bool false)", "(v-bool true)")
    outcome("missing-carry", "overflowing-add-carry", "(v-int k-u64 0)", "(v-int k-u64 18446744073709551616)")

    # Every failing case claimed to return instead, and to fail differently.
    for tag, case in cases.items():
        probe = run(tag)
        if probe.failure is None:
            continue
        outcome("failure-must-fail", tag, probe.out, f"(finished (v-struct 0 vnil) {probe.before})",
                " returns")
        other = "(faulted (trap overflow))" if "overflow" not in probe.out else \
            "(faulted (refuse (memory-fault m-outside)))"
        outcome("failure-must-fail", tag, probe.out, other, " other-fault")

    # The caller reads what was there before the call.
    for tag in ("charge-lowered", "charge-exact", "append-stored"):
        r = run(tag)
        memory = r.out[r.out.index("(memory-of "):-1]
        if memory == r.before:
            fail(f"stale read {tag}: the run changes nothing")
        outcome("stale-post-call-read", tag, memory, r.before)
    r = run("append-denied")
    left = r.claim("left-behind")
    stale = left[:left.index(" ≡ some ")] + f" ≡ some {r.before}"
    result.append(("stale-post-call-read", "append-denied left-behind",
                   statement(r.preamble, "stale", stale, "refl"),
                   statement(r.preamble, "stale", left, "refl")))

    # One case for every theorem: a tick short is not finished, a tick more is not alive.
    seen = set()
    for tag, case in cases.items():
        if case[3] in seen:
            continue
        seen.add(case[3])
        r = run(tag)
        short = f"go {r.steps - 1} {r.initial} ≡ {r.out}"
        result.append(("fuel", f"{tag} one-short", statement(r.preamble, "fuel", short, "refl"),
                       statement(r.preamble, "fuel", r.claim("observed"), "refl")))
        extra = f"alive-after {r.steps} {r.initial} ≡ true"
        result.append(("fuel", f"{tag} one-more", statement(r.preamble, "fuel", extra, "refl"),
                       statement(r.preamble, "fuel", r.claim("pending"), "refl")))

    # A success theorem cannot be applied to arguments that fail.
    for tag, theorem, twin in (
            ("split-at-past-slice", "split-at-run", "split-at-middle"),
            ("split-at-past-array", "split-at-run", "split-at-middle"),
            ("split-at-mut-past-slice", "split-at-mut-run", "split-at-mut-middle"),
            ("from-index-past-array", "from-index-run", "from-index-middle"),
            ("to-index-past-slice", "to-index-run", "to-index-middle"),
            ("mut-from-index-past-slice", "mut-from-index-run", "mut-from-index-middle"),
            ("mut-to-index-past-array", "mut-to-index-run", "mut-to-index-middle"),
            ("to-mut-past-array", "to-mut-run", "to-mut-middle"),
            ("from-mut-past-slice", "from-mut-run", "from-mut-middle"),
            ("between-reversed", "between-run", "between-middle"),
            ("between-end-past-slice", "between-run", "between-middle"),
            ("range-index-end-past-array", "range-index-run", "range-index-middle"),
            ("element-past", "element-run", "element-first"),
            ("from-get-past", "from-get-some-run", "from-get-middle"),
            ("to-get-past", "to-get-some-run", "to-get-middle"),
            ("mut-from-get-past", "mut-from-get-some-run", "mut-from-get-middle"),
            ("mut-to-get-past", "mut-to-get-some-run", "mut-to-get-middle"),
            ("range-get-past", "range-get-some-run", "range-get-middle"),
            ("overflowing-add-carry-flag", "overflowing-add-no-carry", "overflowing-add-plain-flag"),
            ("charge-denied", "charge-run", "charge-lowered"),
            ("append-denied", "append-run", "append-stored")):
        case = cases[tag]
        good = cases[twin]
        theory = theorems[theorem][0]
        bad = Run(tag, case[:3] + (theorem,) + case[4:6] + (good[6],), theorems, starts)
        wrong = bad.text[:bad.text.index("\npub entered")]
        wrong = statement(wrong, "applied", bad.claim("summarized"), bad.proof)
        r = run(twin)
        if r.case[3] != theorem or f"CoreCalls.{theory} use {theorem}\n" not in r.preamble:
            fail(f"premise twin {twin} does not use {theorem}")
        result.append(("missing-premise", f"{tag} {theorem}", wrong,
                       statement(r.preamble, "applied", r.claim("summarized"), r.proof)))

    # A summary is a proof about the body, not an assertion.
    summary_imports = ("from CoreCalls.Exec use Summary, summary\n"
                       "from Heap.Model use heap-memory\n")
    for tag, old, new in (("len-four", "(usize 4)", "(usize 5)"),
                          ("split-at-offset", "(some 2)", "(some 3)"),
                          ("between-middle", "(usize 2)", "(usize 3)"),
                          ("charge-lowered", "(v-bool true)", "(v-bool false)"),
                          ("append-stored", "(finished (v-int k-u64 0)", "(finished (v-int k-u64 1)")):
        r = run(tag)
        config = r.initial[len("(running "):-1]
        head = r.preamble.replace("\n\nbelow :", "\n" + summary_imports + "\nbelow :", 1)
        for text, out in ((False, sub(r.out, old, new, f"summary {tag}")), (True, r.out)):
            kind = f"Summary heap-memory producer-table {config} {r.steps - 1} {out}"
            proof = f"summary heap-memory producer-table {config} {r.steps - 1} _ refl refl"
            if text:
                result[-1] = result[-1][:3] + (statement(head, "trusted", kind, proof),)
            else:
                result.append(("trusted-summary", tag, statement(head, "trusted", kind, proof), None))

    result += caller_statements(run)
    return result


def caller_statements(run):
    """Caller frames across calls."""
    result = []
    r = run("append-stored")
    head = r.preamble.replace(
        "\n\nbelow :", "\nfrom Prim.Native.Nat use zero, suc\nfrom std.List use List\nfrom MirSem.Frame use Frame\n"
        "from std.Option use Option\nfrom MirSem.Value use Value\n"
        "from MirSem.Step use Next\nfrom Heap.Model use Ptr, Mem\n"
        "from CoreCalls.Prelude use unset, put\n\nbelow :", 1) + LOCALS
    # `emitter::charge` is called by the instruction at 13 into local 13; find the
    # tick at which the caller is about to run the next one.
    k = returns_at(r.case)

    def both(label, expression, true, false):
        result.append(("caller-state", label,
                       statement(head, "state", f"{expression} ≡ {false}", "refl"),
                       statement(head, "state", f"{expression} ≡ {true}", "refl")))

    at = f"(go {k} {r.initial})"
    charged = "some (some (v-bool true))"
    cursor = "some (some (v-ptr (ptr 1 none true)))"
    budget = "some (some (v-ptr (ptr 0 none true)))"
    both("result-in-another-local", f"local 13 {at}", charged, "some none")
    both("result-written-elsewhere", f"local 14 {at}", "some none", charged)
    both("wrong-result", f"local 13 {at}", charged, "some (some (v-bool false))")
    both("clobbered-cursor", f"local 1 {at}", cursor, budget)
    both("clobbered-budget", f"local 3 {at}", budget, cursor)
    both("clobbered-output", f"local 0 {at}", "some (some (slice (ptr 3 none true) 1))",
         "some (some (slice (ptr 2 none false) 1))")
    both("wrong-resume-point", f"resume {at}", "some 14", "some 13")
    both("callee-frame-left", f"depth {at}", "some 0", "some 1")

    # The general composition theorem on the first call of `emitter::append`:
    # `len` of the output slice into local 7.
    memory = r.before
    compose = r.preamble.replace(
        "\n\nbelow :",
        "\nfrom Prim.Native.Nat use ℕ, ◌+◌\nfrom MirSem.Frame use at-pc, with-slots\n"
        "from Heap.Model use heap-memory\nfrom InstrTable.Table use producer-table\n"
        "from CoreCalls.Prelude use put\nfrom CoreCalls.Exec use after, call-returns\n"
        "from CoreCalls.Len use len-run\n\nbelow :", 1)
    caller = f"(config {memory} (append-start 0) [])"
    proof = (f"call-returns heap-memory producer-table {caller} _ _ _ _ _ _ _ _ 1 {memory} (usize 1) _ "
             f"refl refl refl refl refl (λ stack. (len-run {memory} (ptr 3 none true) 1 refl 7 stack).eq) refl")

    def returned(slot, value, pc):
        return (f"after heap-memory producer-table 3 (running {caller}) ≡ running (config {memory} "
                f"(with-slots (at-pc (append-start 0) {pc}) (put {slot} {value} (append-start 0).slots)) [])")

    twin = statement(compose, "composed", returned(7, "(usize 1)", 1), proof)
    for label, false in (("wrong-destination", returned(8, "(usize 1)", 1)),
                         ("wrong-value", returned(7, "(usize 2)", 1)),
                         ("clobbered-local", returned(1, "(usize 1)", 1)),
                         ("wrong-resume-point", returned(7, "(usize 1)", 0))):
        result.append(("call-composition", label, statement(compose, "composed", false, proof), twin))
    return result


def returns_at(case):
    """The number of ticks after which `append` is at instruction 14."""
    log = diff.observe(case[1], case[4], 10000)[3]
    ident = diff.model.BY_NAME[case[1]]
    return next(n for n, entry in enumerate(log) if entry == (ident, 14))


def claim_controls(work):
    listed = false_statements()
    false = {f"Claim_{n}_{name_of(label)}": text for n, (_, label, text, _) in enumerate(listed)}
    true = {}
    for n, (_, label, _, twin) in enumerate(listed):
        if twin not in true.values():
            true[f"Reason_{n}_{name_of(label)}"] = twin

    project = make_project(mkdir(work / "true"), true)
    cache = work / "true-cache"
    build = antt(project, cache)
    if not accepted(build):
        fail("the true twins are not all admitted", build.stdout)
    names = [f"Cases.{m}.{re.findall(r'^pub ([\w-]+) :', t, re.M)[-1]}" for m, t in true.items()]
    report = antt_core(cache, names)
    if not audited(report, len(names)):
        fail("antt-core replay of the true twins", report.stdout)
    print(f"  {len(true)} true twins admitted and replayed in both kernels, axioms: none")

    project = make_project(mkdir(work / "false"), false)
    build = antt(project, work / "false-cache")
    found = refusals(build)
    expected = {(m, re.findall(r"^pub ([\w-]+) :", t, re.M)[-1]) for m, t in false.items()}
    if build.returncode != 1 or set(found) != expected or set(found.values()) != {"TypeMismatch"}:
        missing = sorted(expected - set(found))[:20]
        extra = sorted((k, v) for k, v in found.items() if k not in expected or v != "TypeMismatch")[:20]
        fail(f"false statements not refused as expected; missing {missing}; unexpected {extra}",
             build.stdout)
    print(f"  {len(false)} false statements refused by antt as TypeMismatch")
    groups = {}
    for group, *_ in listed:
        groups[group] = groups.get(group, 0) + 1
    return groups, project.parent / "true", cache


# ------------------------------------------------------------- source mutants

PACKAGES = ("instrtable", "mirsem", "heap", "corecalls")


def copy_tree(destination):
    """The four packages side by side, so that a mutated one is the one imported."""
    for package in PACKAGES:
        source = BOOTSTRAP / package
        shutil.copytree(source / "src", destination / package / "src")
        config = json.loads((source / "antt-project.json").read_text())
        config["mounts"] = {k: v if k in ("InstrTable", "MirSem", "Heap") else str((source / v).resolve())
                            for k, v in config["mounts"].items()}
        (destination / package / "antt-project.json").write_text(json.dumps(config, indent=2) + "\n")
    return destination


# (name, module, exact text, replacement, occurrences, declaration that must refuse it)
MUTANTS = [
    ("len-returns-zero", "Len", "(usize n))", "(usize 0))", 3, "len-step0"),
    ("len-one-tick-short", "Len", "Go 2 (", "Go 1 (", 2, "len-step0"),
    ("len-one-tick-more", "Len", "alive-after 1", "alive-after 2", 2, "len-short"),
    ("split-right-too-long", "SplitAt",
     "split-at-result = pair (slice (ptr a idx w) k) (slice (ptr a (some (origin idx + k)) w) (n - k))",
     "split-at-result = pair (slice (ptr a idx w) k) (slice (ptr a (some (origin idx + k)) w) n)",
     1, "split-at-rest"),
    ("element-base-ignored", "Element", "element-result = v-ptr (ptr a (some (origin idx + i)) w)",
     "element-result = v-ptr (ptr a (some i) w)", 1, "element-run"),
    ("add-loses-carry", "OverflowingAdd", "(carried ((x + y) % word) (ltb (word - 1 - x) y))",
     "(carried ((x + y) % word) false)", 2, "overflowing-add-run"),
    ("charge-refusal-accepts", "Charge", "stack dst (v-bool false))", "stack dst (v-bool true))", 1,
     "charge-refused-run"),
    ("append-budget-not-charged", "Append", "(append-memory (budget - 1) 1 x false x)",
     "(append-memory budget 1 x false x)", 1, "append-run"),
    ("append-committed-budget-lost", "Append", "≡ some (append-memory (budget - 1) 0 x true y)",
     "≡ some (append-memory budget 0 x true y)", 1, "append-denied-before"),
    ("call-skips-resume-point", "Exec",
     "≡ running (config m' (with-slots (at-pc c.frame (c.frame.pc + 1)) slots) c.stack)",
     "≡ running (config m' (with-slots c.frame slots) c.stack)", 1, "call-returns"),
    ("segments-do-not-compose", "Exec", "Reaches (a + b) x z", "Reaches (a + b) x y", 1, "seq"),
    ("result-in-next-local", "Frames", "read-slot declarations sc i ys ≡ done v",
     "read-slot declarations sc (suc i) ys ≡ done v", 1, "written-value"),
    ("routine-count", "Coverage", "≡ 18", "≡ 17", 1, "linked-routine-count"),
    ("instruction-count", "Coverage", "≡ 244", "≡ 243", 1, "linked-instruction-count"),
]

# A wrong instruction in a linked `core::` body:
# (name, table module, exact text, replacement, package module, declaration that must refuse it)
BODIES = [
    ("len-reads-the-pointer", "CoreSliceImplRefSliceAT3Len",
     "instr 15621 (assign 1 (con 11 (ns [ (con 0 (ns [ (num 0) ])), (num 0), (num 1) ])))",
     "instr 15621 (assign 1 (con 11 (ns [ (con 0 (ns [ (num 0) ])), (num 0), (num 0) ])))",
     "Len", "len-step0"),
    ("split-halves-swapped", "CoreSliceImplRefSliceATSplitAt",
     "instr 16479 (assign 2 (con 10 (ns [ (con 9 (ns [ (num 2) ])), (num 0), "
     "(seq (ns [ (con 0 (ns [ (num 6) ])), (con 0 (ns [ (num 8) ])) ])) ])))",
     "instr 16479 (assign 2 (con 10 (ns [ (con 9 (ns [ (num 2) ])), (num 0), "
     "(seq (ns [ (con 0 (ns [ (num 8) ])), (con 0 (ns [ (num 6) ])) ])) ])))",
     "SplitAt", "split-at-rest"),
    ("between-end-is-start", "CoreSliceIndexBetween",
     "instr 16046 (call 7 88727284822158001 (ns [ (con 0 (ns [ (num 0) ])) ]) "
     "(ns [ (con 0 (ns [ (num 0) ])), (con 0 (ns [ (num 2) ])) ]))",
     "instr 16046 (call 7 88727284822158001 (ns [ (con 0 (ns [ (num 0) ])) ]) "
     "(ns [ (con 0 (ns [ (num 0) ])), (con 0 (ns [ (num 1) ])) ]))", "Between", None),
    ("add-result-swapped", "CoreNumUnsignedArithmeticImplU64OverflowingAdd",
     "(seq (ns [ (con 0 (ns [ (num 3) ])), (con 0 (ns [ (num 4) ])) ])) ]))),\n    instr 30334",
     "(seq (ns [ (con 0 (ns [ (num 4) ])), (con 0 (ns [ (num 3) ])) ])) ]))),\n    instr 30334",
     "OverflowingAdd", "overflowing-add-run"),
    ("get-branches-inverted", "CoreSliceIndexImplSliceIndexATForRangeFromUsizeGet",
     "instr 21251 (branch (con 0 (ns [ (num 3) ])) 4 7)",
     "instr 21251 (branch (con 0 (ns [ (num 3) ])) 7 4)", "RangeFromGet", None),
    ("element-returns-base", "CoreSliceElement",
     "instr 16629 (assign 2 (con 0 (ns [ (con 0 (ns [ (num 8) ])) ])))",
     "instr 16629 (assign 2 (con 0 (ns [ (con 0 (ns [ (num 5) ])) ])))", "Element", "element-run"),
]


def mutant_controls(work):
    """Each wrong statement or body must be refused; the unchanged copy passes."""
    positive = copy_tree(mkdir(work / "mutant-none"))
    build = antt(positive / "corecalls", work / "mutant-none-cache")
    if not accepted(build):
        fail("the unmutated copy of the packages is refused", build.stdout)
    listed = [("source-mutant", name, Path("corecalls/src") / f"{module}.antt", old, new, count, module, by)
              for name, module, old, new, count, by in MUTANTS]
    listed += [("core-body-mutant", name, Path("instrtable/src/Fn") / f"{fn}.antt", old, new, 1, module, by)
               for name, fn, old, new, module, by in BODIES]
    groups = {}
    for group, name, path, old, new, count, module, by in listed:
        copy = copy_tree(mkdir(work / f"mutant-{name}"))
        source = copy / path
        text = source.read_text()
        if text.count(old) != count:
            fail(f"mutant {name}: the original text occurs {text.count(old)} times, not {count}")
        source.write_text(text.replace(old, new))
        build = antt(copy / "corecalls", work / f"mutant-{name}-cache")
        found = refusals(build)
        # A mutant that does not parse or resolve would be no evidence.
        broken = [k for k, kind in found.items() if kind in ("Scope", "Layout", "Parse")]
        here = {n: kind for (m, n), kind in found.items() if m == module}
        if build.returncode != 1 or broken or not here or (by and by not in here):
            fail(f"mutant {name} was not refused at {module}.{by}: {found}", build.stdout)
        shown = by or sorted(here)[0]
        print(f"  {group} {name:30} refused at {module}.{shown}: {here[shown]}")
        groups[group] = groups.get(group, 0) + 1
    return groups


# ------------------------------------------------------------- core tampering

# (name, suffix of the true twin printed to core text, exact core text, replacement)
TAMPERS = [
    ("fuel-budget", "append_stored_run", "(\\nat 66)", "(\\nat 65)"),
    ("committed-budget", "append_stored_run", '"MirSem.Value.k-u64" (\\nat 4)', '"MirSem.Value.k-u64" (\\nat 5)'),
    ("boolean", "overflowing_add_carry_flag_run", '"std.Bool.true"', '"std.Bool.false"'),
    ("caller-local", "result_in_another_local", "(\\nat 13)", "(\\nat 14)"),
    ("destination", "wrong_destination", '"CoreCalls.Prelude.put" (\\nat 7)', '"CoreCalls.Prelude.put" (\\nat 8)'),
    ("other-theorem", "charge_lowered_theorem", '"CoreCalls.Charge.charge-run"',
     '"CoreCalls.Charge.charge-refused-run"'),
]


def core_controls(work, project, cache):
    """Print true twins to core text; both kernels accept them, not tampered ones."""
    inputs = mkdir(work / "core-inputs")
    for artifact in cache.glob("*.oantt"):
        if not artifact.name.startswith("Cases."):
            (inputs / artifact.name).write_bytes(artifact.read_bytes())
    printed = {}
    for name, suffix, old, new in TAMPERS:
        sources = sorted((project / "src").glob(f"Reason_*_{suffix}.antt"))
        if not sources:
            fail(f"core tamper {name}: no true twin named {suffix}")
        module = sources[0].stem

        def replay(label, text):
            path = mkdir(work / f"core-{label}") / f"Cases.{module}.core.antt"
            path.write_text(text)
            return subprocess.run(["antt-core", "--kernel", "both", "--allow-native-ext", "nat", "-j", "3",
                                   str(inputs), str(path)], text=True, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT)

        if module not in printed:
            result = subprocess.run(["antt", "print", f"src/{module}.antt"], cwd=project, text=True,
                                    env=dict(os.environ, ANTT_CACHE_DIR=str(cache)),
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if result.returncode:
                fail("antt print", result.stderr)
            printed[module] = result.stdout
            report = replay(f"true-{module}", result.stdout)
            if report.returncode != 0 or not report.stdout.rstrip().endswith("passed"):
                fail(f"antt-core refuses the untampered core text of {module}", report.stdout)
        if old not in printed[module]:
            fail(f"core tamper {name}: {old} does not occur")
        report = replay(name, printed[module].replace(old, new, 1))
        if report.returncode != 1 or "TypeMismatch" not in report.stdout:
            fail(f"core tamper {name} was not refused by antt-core", report.stdout)
        print(f"  core tamper {name:18} refused by antt-core: TypeMismatch")
    return len(TAMPERS)


# ----------------------------------------------------------------------- main

def controls(work):
    groups, project, cache = claim_controls(work)
    groups.update(mutant_controls(work))
    groups["core-tamper"] = core_controls(work, project, cache)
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
