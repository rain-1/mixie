#!/usr/bin/env python3
"""Controls: what must be refused is refused, next to a true twin that is not.

* certificates with a missing arm, an invented contradiction, a wrong store,
  wrong evidence or cutpoint claims, or the wrong code;
* false statements about the pilots;
* weakened checkers: each breaks the soundness proof, so no part of the check
  that is removed here was idle;
* tampered core text, refused by both stock kernels.

The unmutated package is the true twin of every mutant: it is checked first and
each mutant differs from it by the stated edit alone. No solver is used.

    python3 -B controls.py
"""
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from project import HERE, KERNELS, antt, antt_core, copy_package, run, tool

CHARGE = "src/Pilot/ChargeCert.antt"
MERGE = "src/Pilot/MergeCert.antt"
FRESH = "src/Pilot/FreshCert.antt"


def fail(message, output=""):
    sys.exit(output[-6000:] + f"\nFAIL {message}")


# ------------------------------------------------------------- text surgery

def once(old, new, occurrence=0):
    def edit(text):
        places = [m.start() for m in re.finditer(re.escape(old), text)]
        if len(places) <= occurrence:
            fail(f"mutant text not found: {old!r} #{occurrence}")
        at = places[occurrence]
        return text[:at] + new + text[at + len(old):]
    return edit


def closing(text, at):
    """The index just after the parenthesis group that opens at `at`."""
    depth = 0
    for i in range(at, len(text)):
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        if depth == 0:
            return i + 1
    fail("unbalanced certificate text")


def arm(kind, occurrence, new):
    """Replace the `occurrence`-th arm of that kind, subtree and all."""
    def edit(text):
        places = [m.start() for m in re.finditer(re.escape(f"({kind}"), text)]
        if len(places) <= occurrence:
            fail(f"no {kind} #{occurrence}")
        at = places[occurrence]
        return text[:at] + new + text[closing(text, at):]
    return edit


def both(*edits):
    def edit(text):
        for one in edits:
            text = one(text)
        return text
    return edit


def definition(name, body):
    """Replace a generated definition's right-hand side."""
    def edit(text):
        found = re.subn(rf"^{name} =\n    .*?(?=\n\nabbrev)", lambda _: f"{name} =\n    {body}", text,
                        flags=re.M | re.S)
        if found[1] != 1:
            fail(f"no definition {name}")
        return found[0]
    return edit


def everywhere(old, new):
    def edit(text):
        if old not in text:
            fail(f"mutant text not found: {old!r}")
        return text.replace(old, new)
    return edit


IDENTITY = ", ".join(f"t-var {i}" for i in range(10))
SELF_LOOP = (f"t-cut 0 [] 1\n      (record {{ vars = [ {IDENTITY} ]; bools = [ f-var 0, f-var 1 ] }})\n"
             "      [ [ (0, 1) ], [ (1, 1) ], [ (2, 1) ], [ (3, 1) ], [ (4, 1) ] ]")
ROW_TARGET = ", (fle (t-add (t-mul (t-add (t-lit 1) (t-mul (t-lit 2) (t-var 3))) (t-var 4)) " \
    "(t-add (t-lit 1) (t-mul (t-lit 2) (t-var 3)))) (t-var 2))"

# (what it is, file, edit)
CERTIFICATES = [
    ("charge: refusal arm missing", CHARGE, arm("a-live", 0, "a-missing")),
    ("charge: payment arm missing", CHARGE, arm("a-live", 1, "a-missing")),
    ("charge: invented UNSAT, no evidence", CHARGE, arm("a-live", 0, "(a-dead (r-false []))")),
    ("charge: invented UNSAT, irrelevant fact", CHARGE, arm("a-live", 1, "(a-dead (r-false [ (0, 1) ]))")),
    ("charge: invented UNSAT, no such disequality", CHARGE, arm("a-live", 0, "(a-dead (r-ne 0 [] []))")),
    ("charge: counter not debited", CHARGE,
     once("(b-cell k-u64 (t-sub (t-var 0) (t-var 1)))", "(b-cell k-u64 (t-var 0))")),
    ("charge: wrong return value", CHARGE, once("(f-lit true)", "(f-lit false)")),
    ("charge: underflow evidence dropped", CHARGE, once("[ [ (0, 1) ] ]", "[]")),
    ("charge: unused evidence", CHARGE, once("t-split 3 []", "t-split 3 [ [] ]")),
    ("charge: one step short", CHARGE, once("t-split 3 []", "t-split 2 []")),
    ("charge: mismatched code, jump target", CHARGE, once("(goto 6)", "(goto 5)")),
    ("charge: mismatched code, stored operand", CHARGE,
     once("(seq nnil) ])) (con 0 (ns [ (num 8) ])))", "(seq nnil) ])) (con 0 (ns [ (num 7) ])))")),
    ("charge: code of another function", CHARGE, once("certified code fn-emitter-charge program", "certified code fn-analysis-merge program")),
    ("merge: loop-exit arm missing", MERGE, arm("a-live", -1, "a-missing")),
    ("merge: first body arm missing", MERGE, arm("a-live", 2, "a-missing")),
    ("merge: invented UNSAT on a live body", MERGE, arm("a-live", 2, "(a-dead (r-false [ (4, 1) ]))")),
    ("merge: loop claims the same row again", MERGE,
     once("(t-add (t-var 9) (t-lit 1))", "(t-var 9)")),
    ("merge: empty segment that returns to itself", MERGE, definition("tree-1", SELF_LOOP)),
    ("merge: loop segment missing", MERGE, once(", record { cut = cut-1; tree = tree-1 }", "")),
    ("merge: returned memory has an extra store", MERGE,
     once("[ (b-array 0 (t-var 0) s-nil) ]))", "[ (b-array 0 (t-var 0) (s-cons (t-var 1) (t-lit 1) s-nil)) ]))")),
    ("merge: store without the target row's bound", MERGE, everywhere(ROW_TARGET, "")),
    ("merge: mismatched code, loop target", MERGE, once("(goto 21)", "(goto 23)")),
    ("fresh: refutation points at another fact", FRESH, once("(r-ne 19", "(r-ne 5")),
    ("fresh: refutation multiplier changed", FRESH, once("(r-false [ (6, 1)", "(r-false [ (6, 0)")),
    ("fresh: premise `regs <= dst` removed", FRESH, everywhere(", (fle (t-var 3) (t-var 6))", "")),
    ("fresh: premise `facts[to] <= 0` removed", FRESH, everywhere(", (fle (t-var 10) (t-lit 0))", "")),
]

# (what it is, file, edit)
STATEMENTS = [
    ("charge paid in nine steps", "src/Pilot/Charge.antt",
     both(once("producer-table 10 start ≡ returned (c - amount) true",
               "producer-table 9 start ≡ returned (c - amount) true"),
          once("producer-table 10) start-is", "producer-table 9) start-is"),
          once("conclude 9 true", "conclude 8 true"))),
    ("charge paid but answers false", "src/Pilot/Charge.antt",
     once("returned (c - amount) true", "returned (c - amount) false")),
    ("charge refused yet debits", "src/Pilot/Charge.antt",
     once("returned c false", "returned (c - amount) false")),
    ("a fresh jump returns false", "src/Pilot/Merge.antt",
     once("≡ finished (v-bool true) m)", "≡ finished (v-bool false) m)")),
]

# Weaker checkers: (what is dropped, file, old, new)
CHECKERS = [
    ("a missing arm is accepted", "src/Cert.antt",
     "check-arm s a-missing = false", "check-arm s a-missing = true"),
    ("a contradiction is not checked", "src/Cert.antt",
     "check-arm s (a-dead r) = refutes s.facts r", "check-arm s (a-dead r) = true"),
    ("returned memory is not compared", "src/Cert.antt",
     "&& blocks-eq s.blocks blocks", "&& true"),
    ("a cutpoint may take no step", "src/Cert.antt", "ltb 0 n && after-run", "true && after-run"),
    ("cutpoint facts are not proved", "src/Cert.antt",
     "(check-le have (sub-term s a) (sub-term s b) ev && match-facts s have want evs)",
     "match-facts s have want evs"),
    ("array stores are not bounds-checked", "src/Step.antt",
     "bind-option (proven fs (t-add j (t-lit 1)) n evs) λ rest. some (b-array a n (s-cons j u s), rest)",
     "some (b-array a n (s-cons j u s), evs)"),
    ("subtraction may underflow", "src/Step.antt",
     "bind-option (proven fs b a evs) λ rest.\n    some (v-word k (t-sub a b),\n"
     "      [ fle (t-add (t-sub a b) b) a, fle a (t-add (t-sub a b) b) ], rest)",
     "some (v-word k (t-sub a b),\n"
     "      [ fle (t-add (t-sub a b) b) a, fle a (t-add (t-sub a b) b) ], evs)"),
    ("read-only memory may be written", "src/Step.antt",
     "store-to i at false v s evs = none",
     "store-to i at false v s evs =\n    bind-option (nth-block i s.blocks) λ b. "
     "store-block i (stored b at v s.facts evs) s.blocks"),
]


# Names a mutant may introduce that the generated module had no use for.
NAMES = {"a-missing": "SegCert.Cert", "a-dead": "SegCert.Cert", "r-false": "SegCert.Facts",
         "r-ne": "SegCert.Facts", "s-cons": "SegCert.Linear", "f-var": "SegCert.State",
         "fn-analysis-merge": "InstrTable.Fn.AnalysisMerge"}


def imported(text):
    """Add the imports a mutant's new names need."""
    if not text.startswith("-- GENERATED"):
        return text
    header = "\n".join(l for l in text.splitlines() if l.startswith("from "))
    for name, module in NAMES.items():
        word = rf"(?<![\w-]){name}(?![\w-])"
        if re.search(word, text) and not re.search(word, header):
            text = text.replace("from std.Path", f"from {module} use {name}\nfrom std.Path", 1)
    return text


def mutate(base, cache, work, path, edit):
    """Apply one edit to a copy; (antt's exit code, its output)."""
    scratch = work / "mutant"
    shutil.rmtree(scratch, ignore_errors=True)
    project = copy_package(scratch / "project")
    shutil.copytree(cache, scratch / "cache")
    target = project / path
    before = target.read_text()
    after = edit(before)
    if after == before:
        fail(f"an edit of {path} changed nothing")
    target.write_text(imported(after))
    build = antt(project, scratch / "cache")
    return build.returncode, build.stdout


def refused(code, output, what):
    """Refused by the type checker or the kernel, not by the parser or scoping."""
    errors = re.findall(r"^src/(\S+?):\d+:\d+: ([A-Za-z]+): (.*)$", output, re.M)
    real = [e for e in errors if e[1] != "warning"]
    kinds = {kind for _, kind, _ in real}
    if code != 1 or not real or kinds & {"Parse", "Scope"} or "TypeMismatch" not in kinds:
        fail(f"{what}: not refused as expected", output)
    named = sorted({m for _, kind, text in real if kind == "TypeMismatch"
                    for m in re.findall(r"in `([\w.-]+)`", text)})
    return ", ".join(named)


def certificate_and_statement_controls(base, cache, work):
    for title, group in (("certificates", CERTIFICATES), ("statements", STATEMENTS)):
        for what, path, edit in group:
            named = refused(*mutate(base, cache, work, path, edit), what)
            # A bad certificate must fail its own acceptance, not something incidental.
            if group is CERTIFICATES and "replayed" not in named.split(", "):
                fail(f"{what}: the certificate's own acceptance did not fail [{named}]")
            print(f"  refused: {what}  [{named}]", flush=True)
        print(f"PASS {len(group)} false {title} refused")


def checker_controls(base, cache, work):
    for what, path, old, new in CHECKERS:
        named = refused(*mutate(base, cache, work, path, once(old, new)), what)
        if set(named.split(", ")) <= {"replayed", ""}:
            fail(f"checker where {what}: only the pilots failed, not the soundness proof")
        print(f"  refused: checker where {what}  [{named}]", flush=True)
    print(f"PASS {len(CHECKERS)} weakened checkers break the soundness proof")


# ------------------------------------------------------------- core tampering

# (what it is, module, definition, exact core text, replacement)
TAMPERS = [
    ("charge certificate leaves the counter", "Pilot.ChargeCert", "SegCert.Pilot.ChargeCert.tree-0",
     '("SegCert.Linear.t-sub" ("SegCert.Linear.t-var" (\\nat 0)) ("SegCert.Linear.t-var" (\\nat 1)))',
     '("SegCert.Linear.t-var" (\\nat 0))'),
    ("charge certificate takes one step less", "Pilot.ChargeCert", "SegCert.Pilot.ChargeCert.tree-0",
     '"SegCert.Cert.t-split" (\\nat 3)', '"SegCert.Cert.t-split" (\\nat 2)'),
    ("charge theorem answers false", "Pilot.Charge", "SegCert.Pilot.Charge.charge-paid.@unfolding",
     '"std.Bool.true"', '"std.Bool.false"'),
    ("fresh theorem answers false", "Pilot.Merge", "SegCert.Pilot.Merge.Ends.@abbrev",
     '"std.Bool.true"', '"std.Bool.false"'),
]


def tamper(text, name, old, new):
    """Edit the first occurrence of `old` from the line that declares or defines `name`."""
    start = re.search(rf'^"{re.escape(name)}" [:=]', text, re.M)
    if not start:
        fail(f"no core item {name}")
    head, tail = text[:start.start()], text[start.start():]
    old, new = old.replace("\\\\", "\\"), new.replace("\\\\", "\\")
    if old not in tail:
        fail(f"core text not found after {name}: {old}")
    return head + tail.replace(old, new, 1)


def imports(module):
    text = (HERE / "src" / f"{module.replace('.', '/')}.antt").read_text()
    return set(re.findall(r"SegCert\.(Pilot\.\w+)", text))


def core_controls(cache, work):
    """Both kernels accept a module printed to core text, and refuse it tampered."""
    pilots = [f"Pilot.{p.stem}" for p in (HERE / "src/Pilot").glob("*.antt")]
    for what, module, name, old, new in TAMPERS:
        # Everything but this module and what imports it comes from the cache.
        gone = {module}
        while True:
            more = {m for m in pilots if imports(m) & gone} - gone
            if not more:
                break
            gone |= more
        inputs = work / "core-inputs"
        shutil.rmtree(inputs, ignore_errors=True)
        shutil.copytree(cache, inputs)
        for stale in gone:
            (inputs / f"SegCert.{stale}.oantt").unlink(missing_ok=True)
        printed = run([tool("antt"), "print", f"src/{module.replace('.', '/')}.antt"], HERE, cache)
        if printed.returncode:
            fail(f"antt print {module}", printed.stdout)
        core = printed.stdout[printed.stdout.find("\n\"") + 1:] if not printed.stdout.startswith(("--", '"')) \
            else printed.stdout

        path = work / f"SegCert.{module}.core.antt"
        path.write_text(core)
        true = antt_core(inputs, extra=[path])
        if true.returncode or not true.stdout.rstrip().endswith("passed"):
            fail(f"{what}: the untampered core text does not pass", true.stdout)
        path.write_text(tamper(core, name, old, new))
        # A combined replay stops at its first refusal.
        for kernel in KERNELS:
            report = antt_core(inputs, extra=[path], kernel=kernel)
            out = report.stdout
            if report.returncode != 1 or out.rstrip().endswith("passed") or "mismatch" not in out.lower():
                fail(f"{what}: {kernel} kernel did not refuse tampered core text", out)
        print(f"  refused by both kernels: {what}", flush=True)
    print(f"PASS {len(TAMPERS)} tampered core texts refused by both stock kernels")


def main():
    start = time.time()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        base = copy_package(work / "true")
        cache = work / "cache"
        build = antt(base, cache)
        if build.returncode or " 0 not," not in build.stdout or "warning:" in build.stdout:
            fail("the true twin is not admitted", build.stdout)
        print("true twin admitted: " + build.stdout.strip().splitlines()[-1])
        certificate_and_statement_controls(base, cache, work)
        checker_controls(base, cache, work)
        core_controls(cache, work)
    print(f"PASS all controls in {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
