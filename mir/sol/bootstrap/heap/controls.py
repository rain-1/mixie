#!/usr/bin/env python3
"""Negative controls: what `antt` and `antt-core` must refuse.

* false statements about concrete accesses, each with a true twin;
* theorems applied without their separation premise, each with a true twin;
* tampered results of runs that `Machine` really made;
* wrong memory semantics (source mutants), each refused at a named theorem;
* tampered core text, refused by both stock kernels.

    python3 -B controls.py [--work DIR]
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from project import HERE, MIRSEM, antt, antt_core, audited, copy_package, make_project

sys.path.append(str(MIRSEM))
import differential as base  # noqa: E402
import edges  # noqa: E402
import witness  # noqa: E402

import executions  # noqa: E402
import faults  # noqa: E402

REFUSAL = re.compile(r"^src/(\w+)\.antt:\d+:\d+: (\w+): (?:in `([^`]+)`|.*\(in `([^`]+)`\))", re.M)


def fail(message, output=""):
    sys.exit(output[-6000:] + "\nFAIL " + message)


def summary_of(build):
    lines = [l for l in build.stdout.splitlines() if "checked together" in l]
    return lines[-1] if lines else ""


def accepted(build):
    return build.returncode == 0 and " 0 not," in summary_of(build)


def refusals(build):
    """(module, declaration) -> kind, for declarations refused on their own account."""
    return {(m, a or b): kind for m, kind, a, b in REFUSAL.findall(build.stdout)
            if kind not in ("DependsOnUnadmitted", "note", "warning")}


def replayed(cache, names):
    report = antt_core(cache, names)
    if not audited(report, len(names)):
        fail("antt-core replay of the positive twins", report.stdout)


def refuted(build, expected):
    """`antt` refused exactly the expected declarations, each as a TypeMismatch."""
    seen = refusals(build)
    if build.returncode != 1 or set(seen) != set(expected) or set(seen.values()) != {"TypeMismatch"}:
        missing = sorted(set(expected) - set(seen))
        extra = sorted((k, v) for k, v in seen.items() if k not in set(expected) or v != "TypeMismatch")
        fail(f"controls were not refused as expected; missing {missing}; unexpected {extra}",
             build.stdout)


def mkdir(path):
    path.mkdir()
    return path


# ------------------------------------------------------------- claim twins

PRELUDE = """from MirSem.Value use Value, v-int, v-array, v-struct, vnil, vcons, k-u64
from MirSem.Fault use Res, done, bind
from MirSem.Memory use step-offset, step-field
from Heap.Model use Ptr, pointer-to, freeze, Mem, read, write, release, extended, fresh-pointer, follow-steps, fault, m-uninitialized, m-one-past, m-read-only, m-outside, m-inactive, m-shared, m-dead, m-bounds, m-split, m-shape, m-overlap
from Heap.Separation use apart
from Heap.Views use Span, span, shared, get, set, take, drop, split-at, subspan, disjoint-spans, disjoint-sound, Separate, set-frame, both-mutable
from Heap.Laws use write-frame
from Heap.Copy use copy
from Heap.Steps use sound-check
from Heap.Examples use sample, work, element, word, words4
from std.List use [], ◌∷◌
from std.Bool use Bool, true, false
from std.Option use none, some
from std.Path use ◌≡◌, refl
"""

WRITE = "bind (set sample work 1 (word 99)) "
FREED = "bind (release sample 1) "

# (name, expression, true value, false value)
FACTS = [
    # views, splitting and indexing
    ("split-halves", "split-at work 3", "done (span 1 0 3 true, span 1 3 1 true)",
     "done (span 1 0 3 true, span 1 2 2 true)"),
    ("split-past-the-end", "split-at work 5", "fault m-split", "done (span 1 0 4 true, span 1 4 0 true)"),
    ("split-empty-left", "get sample (take work 0) 0", "fault m-bounds", "done (word 1)"),
    ("split-empty-right", "get sample (drop work 4) 0", "fault m-bounds", "done (word 4)"),
    ("left-half-bounded", "get sample (take work 2) 2", "fault m-bounds", "done (word 3)"),
    ("right-half-indexes", "get sample (drop work 2) 1", "done (word 4)", "done (word 2)"),
    ("subspan-reversed", "subspan work 3 2", "fault m-split", "done (span 1 3 0 true)"),
    ("subspan-past", "subspan work 1 5", "fault m-split", "done (span 1 1 4 true)"),
    ("view-one-past", "get sample work 4", "fault m-bounds", "done (word 0)"),
    ("view-one-past-store", "set sample work 4 (word 0)", "fault m-bounds", "done sample"),
    # disjointness and aliasing
    ("adjacent-disjoint", "disjoint-spans (span 1 0 2 true) (span 1 2 2 true)", "true", "false"),
    ("overlap-rejected", "disjoint-spans (span 1 0 3 true) (span 1 2 2 true)", "false", "true"),
    ("self-overlap", "disjoint-spans work work", "false", "true"),
    ("nested-overlap", "disjoint-spans work (span 1 1 1 true)", "false", "true"),
    ("mutable-overlap-refused", "both-mutable (span 1 0 3 true) (span 1 2 2 true)", "fault m-overlap",
     "done (span 1 0 3 true, span 1 2 2 true)"),
    ("mutable-self-refused", "both-mutable work work", "fault m-overlap", "done (work, work)"),
    ("mutable-shared-refused", "both-mutable (shared work) (span 1 4 0 true)", "fault m-shared",
     "done (shared work, span 1 4 0 true)"),
    ("same-place-not-apart", "apart (element 1 0) (element 1 0)", "false", "true"),
    ("permission-not-apart", "apart (element 1 0) (freeze (element 1 0))", "false", "true"),
    ("whole-not-apart-element", "apart (pointer-to 1 none [] true) (element 1 0)", "false", "true"),
    ("prefix-path-not-apart",
     "apart (pointer-to 3 none [ (1, 0) ] true) (pointer-to 3 none [ (1, 0), (0, 0) ] true)",
     "false", "true"),
    ("alias-is-visible", "bind (set sample (span 1 0 3 true) 2 (word 77)) (λ h. get h (span 1 2 2 true) 0)",
     "done (word 77)", "done (word 3)"),
    ("self-alias-is-visible", WRITE + "(λ h. get h work 1)", "done (word 99)", "done (word 2)"),
    ("neighbour-kept", WRITE + "(λ h. get h work 0)", "done (word 1)", "done (word 99)"),
    ("other-allocation-kept", WRITE + "(λ h. read h (element 0 1))", "done (word 11)", "done (word 99)"),
    ("whole-load-sees-store", WRITE + "(λ h. read h (pointer-to 1 none [] true))",
     "done (words4 1 99 3 4)", "done (words4 1 2 3 4)"),
    # one past the end
    ("one-past-load", "read sample (element 1 4)", "fault m-one-past", "done (word 0)"),
    ("one-past-store", "write sample (element 1 4) (word 0)", "fault m-one-past", "done sample"),
    ("one-past-address", "follow-steps sample [ step-offset 4 ] (pointer-to 1 none [] true)",
     "done (element 1 4)", "fault m-outside"),
    ("two-past-address", "follow-steps sample [ step-offset 5 ] (pointer-to 1 none [] true)",
     "fault m-outside", "done (element 1 5)"),
    ("further-accumulates", "follow-steps sample [ step-offset 3, step-offset 2 ] (pointer-to 1 none [] true)",
     "fault m-outside", "done (element 1 2)"),
    ("offset-of-uninitialized", "follow-steps sample [ step-offset 0 ] (pointer-to 2 none [] true)",
     "fault m-outside", "done (element 2 0)"),
    ("offset-after-field", "follow-steps sample [ step-field 1 0, step-offset 0 ] (pointer-to 3 none [] true)",
     "fault m-shape", "done (element 3 0)"),
    # statics and shared views
    ("static-store", "write sample (element 0 0) (word 0)", "fault m-read-only", "done sample"),
    ("static-whole-store", "write sample (pointer-to 0 none [] true) (word 0)", "fault m-read-only",
     "done sample"),
    ("static-release", "release sample 0", "fault m-read-only", "done sample"),
    ("shared-view-store", "set sample (shared work) 0 (word 0)", "fault m-shared", "done sample"),
    ("shared-pointer-store", "write sample (freeze (element 1 0)) (word 0)", "fault m-shared",
     "done sample"),
    ("shared-pointer-reads", "read sample (freeze (element 1 0))", "done (word 1)", "fault m-shared"),
    # initialization
    ("uninitialized-load", "read sample (pointer-to 2 none [] true)", "fault m-uninitialized",
     "done (word 0)"),
    ("uninitialized-element-store", "write sample (element 2 0) (word 0)", "fault m-uninitialized",
     "done sample"),
    ("fresh-is-uninitialized", "read (extended sample) (fresh-pointer sample)", "fault m-uninitialized",
     "done (word 0)"),
    ("fresh-identity", "fresh-pointer sample", "pointer-to 4 none [] true", "pointer-to 1 none [] true"),
    ("unallocated", "read sample (element 4 0)", "fault m-outside", "done (word 0)"),
    # lifetimes
    ("stale-load", FREED + "(λ h. read h (element 1 0))", "fault m-dead", "done (word 1)"),
    ("stale-view", FREED + "(λ h. get h work 0)", "fault m-dead", "done (word 1)"),
    ("stale-store", FREED + "(λ h. write h (element 1 0) (word 0))", "fault m-dead", "done sample"),
    ("stale-address", FREED + "(λ h. follow-steps h [ step-offset 0 ] (pointer-to 1 none [] true))",
     "fault m-dead", "done (element 1 0)"),
    ("stale-after-allocate", FREED + "(λ h. read (extended h) (element 1 0))", "fault m-dead",
     "fault m-uninitialized"),
    ("double-release", FREED + "(λ h. release h 1)", "fault m-dead", "done sample"),
    ("release-keeps-others", FREED + "(λ h. read h (element 0 0))", "done (word 10)", "fault m-dead"),
    # projections into aggregates
    ("inactive-field-load", "read sample (pointer-to 3 none [ (0, 0) ] true)", "fault m-inactive",
     "done (word 5)"),
    ("inactive-field-store", "write sample (pointer-to 3 none [ (0, 0) ] true) (word 0)",
     "fault m-inactive", "done sample"),
    ("field-past-arity", "read sample (pointer-to 3 none [ (1, 1) ] true)", "fault m-one-past",
     "done (word 5)"),
    ("field-of-array", "read sample (pointer-to 1 none [ (0, 0) ] true)", "fault m-shape",
     "done (word 1)"),
    ("element-of-struct", "read sample (element 3 0)", "fault m-shape", "done (word 5)"),
    # copy and the statics invariant
    ("copy-result",
     "bind (copy sample (span 0 0 4 false) work 3) (λ h. read h (pointer-to 1 none [] true))",
     "done (words4 10 11 12 4)", "done (words4 10 11 12 13)"),
    ("copy-into-static", "copy sample work (span 0 0 4 true) 1", "fault m-read-only", "done sample"),
    ("copy-too-long", "copy sample work (span 1 0 2 true) 3", "fault m-bounds", "done sample"),
    ("writable-static-unsound",
     "sound-check record { blocks = sample.blocks; statics = [ (7, 1) ] }", "false", "true"),
    ("dangling-static-unsound",
     "sound-check record { blocks = sample.blocks; statics = [ (7, 9) ] }", "false", "true"),
]

# Theorems used with and without the premise that makes them true.
# (name, statement, proof with the premise, statement and proof without it)
PREMISES = [
    ("write-frame-needs-apart",
     "(after : Mem) → write sample (element 1 0) (word 9) ≡ done after → "
     "read after (element 1 1) ≡ read sample (element 1 1)",
     "λ after w. write-frame sample (element 1 0) (element 1 1) (word 9) after w refl",
     "(after : Mem) → write sample (element 1 0) (word 9) ≡ done after → "
     "read after (element 1 0) ≡ read sample (element 1 0)",
     "λ after w. write-frame sample (element 1 0) (element 1 0) (word 9) after w refl"),
    ("set-frame-needs-separate",
     "(after : Mem) → set sample (span 1 0 2 true) 0 (word 9) ≡ done after → "
     "get after (span 1 2 2 true) 0 ≡ get sample (span 1 2 2 true) 0",
     "λ after w. set-frame sample (span 1 0 2 true) (span 1 2 2 true) 0 0 (word 9) after w "
     "(disjoint-sound (span 1 0 2 true) (span 1 2 2 true) refl)",
     "(after : Mem) → set sample (span 1 0 2 true) 0 (word 9) ≡ done after → "
     "get after (span 1 0 2 true) 0 ≡ get sample (span 1 0 2 true) 0",
     "λ after w. set-frame sample (span 1 0 2 true) (span 1 0 2 true) 0 0 (word 9) after w "
     "(disjoint-sound (span 1 0 2 true) (span 1 0 2 true) refl)"),
    ("disjointness-needs-decision",
     "Separate (span 1 0 2 true) (span 1 2 2 true)",
     "disjoint-sound (span 1 0 2 true) (span 1 2 2 true) refl",
     "Separate (span 1 0 3 true) (span 1 2 2 true)",
     "disjoint-sound (span 1 0 3 true) (span 1 2 2 true) refl"),
]


def claim_modules():
    truth, lie = PRELUDE, PRELUDE
    names, expected = [], []
    for name, expression, true, false in FACTS:
        truth += f"\npub {name} : ({expression}) ≡ ({true})\n{name} = refl\n"
        lie += f"\npub {name} : ({expression}) ≡ ({false})\n{name} = refl\n"
        names.append(f"Cases.Reason_facts.{name}")
        expected.append(("Claim_facts", name))
    for name, statement, proof, wrong, wrong_proof in PREMISES:
        truth += f"\npub {name} : {statement}\n{name} = {proof}\n"
        lie += f"\npub {name} : {wrong}\n{name} = {wrong_proof}\n"
        names.append(f"Cases.Reason_facts.{name}")
        expected.append(("Claim_facts", name))
    modules = {"Reason_facts": witness.prune(truth), "Claim_facts": witness.prune(lie)}
    return modules, names, expected


# ------------------------------------------------------------- tampered runs

def tampered_runs():
    """Real `Machine` runs over the memory of record with one result changed."""
    chosen = {
        "store-in-range": ("(word 99)", "(word 11)"),
        "store-keeps-neighbour": ("(word 12)", "(word 99)"),
        "self-alias": ("(word 99)", "(word 10)"),
        "store-read-only": ("memory-fault 3", "memory-fault 2"),
        "inactive-variant-load": ("memory-fault 5", "memory-fault 1"),
        "element-one-past-load": ("memory-fault 2", "memory-fault 4"),
        "uninitialized-load": ("memory-fault 1", "memory-fault 2"),
    }
    modules, _ = faults.fault_modules()
    out, names, expected = {}, [], []
    for name, (old, new) in chosen.items():
        key = "Fault_" + name.replace("-", "_")
        text = executions.retarget(modules[key][0])
        start = text.index(f"pub outcome-{name} :")
        end = text.index(f"outcome-{name} = refl", start)
        block = text[start:end]
        if old not in block:
            fail(f"tampered run {name}: {old} is not in the outcome")
        out["Reason_" + key] = text
        out["Claim_" + key] = text[:start] + block.replace(old, new, 1) + text[end:]
        names.append(f"Cases.Reason_{key}.outcome-{name}")
        expected.append(("Claim_" + key, f"outcome-{name}"))

    # Real producer functions that split and write through slices.
    selected = {c[0]: c for c in base.cases()}
    for tag in ("split-at-mut-middle", "split-at-middle", "from-mut", "range-from-index-mut"):
        outcome, log, initial, _ = base.run_machine(*selected[tag][1:])
        wrong, count = re.subn(r"\(word (\d+)\)", lambda m: f"(word {int(m[1]) + 1})", outcome,
                               count=1)
        if not count:
            fail(f"tampered run {tag}: no word to change")
        for prefix, value in (("Reason", outcome), ("Claim", wrong)):
            body, _ = base.lemmas(tag, initial, value, log, len(log))
            module = f"{prefix}_Producer_{tag.replace('-', '_')}"
            out[module] = executions.retarget(base.module_text(body))
        names.append(f"Cases.Reason_Producer_{tag.replace('-', '_')}.outcome-{tag}")
        expected.append((f"Claim_Producer_{tag.replace('-', '_')}", f"outcome-{tag}"))
    return out, names, expected


# ------------------------------------------------------------ source mutants

# (name, module, original text, mutant text, declaration that must be refused)
MUTANTS = [
    ("two-past-address", "Model", "within (ltb target (count-values xs + 1)) p target",
     "within (ltb target (count-values xs + 2)) p target", "element-projection"),
    ("one-past-reads", "Model", "item _ vnil = fault m-one-past", "item _ vnil = done MirSem.Value.v-unit",
     "item-set-same"),
    ("statics-writable", "Model", "not-readonly true = fault m-read-only", "not-readonly true = done true",
     "readonly-inv"),
    ("shared-views-write", "Model", "may-write false = fault m-shared", "may-write false = done true",
     "writable-inv"),
    ("dead-blocks-open", "Model", "alive false b = fault m-dead", "alive false b = done b",
     "alive-inv"),
    ("write-revives-mode", "Model", "install h a b v = done (with-block h a (block b.live b.readonly (some v)))",
     "install h a b v = done (with-block h a (block b.live false (some v)))", "write-inv"),
    ("allocation-shadows", "Model", "extended h = memory-of (h.blocks ++ [ block true false none ]) h.statics",
     "extended h = memory-of ([ block true false none ] ++ h.blocks) h.statics", "allocate-frame"),
    ("release-keeps-alive", "Model", "retire h a b ok = done (with-block h a (block false b.readonly none))",
     "retire h a b ok = done (with-block h a (block true b.readonly none))", "release-inv"),
    ("store-clobbers-rest", "Model", "set-item zero v (vcons x xs) = vcons v xs",
     "set-item zero v (vcons x xs) = vcons v vnil", "item-set-other"),
    ("field-write-retags", "Model",
     "replace-of true actual i new fields = done (v-struct actual (set-item i new fields))",
     "replace-of true actual i new fields = done (v-struct 0 (set-item i new fields))", "replace-hit"),
    ("prefix-paths-diverge", "Separation", "diverge (x ∷ xs) g = elim g [ [] ↦ false |",
     "diverge (x ∷ xs) g = elim g [ [] ↦ true |", "follow-other"),
    ("whole-apart-from-element", "Separation", "places-apart none (some j) f g = false",
     "places-apart none (some j) f g = true", "select-frame"),
    ("same-element-apart", "Separation", "indices-apart true f g = diverge f g",
     "indices-apart true f g = true", "select-frame"),
    ("overlap-by-one-accepted", "Views",
     "(eqb s.len 0 || eqb t.len 0) || (leb (s.start + s.len) t.start",
     "(eqb s.len 0 || eqb t.len 0) || (leb (s.start + s.len) (t.start + 1)", "disjoint-sound"),
    ("views-unchecked", "Views", "bounded false r = fault m-bounds", "bounded false r = r", "get-outside"),
    ("split-past-allowed", "Views", "cut false s n = fault m-split",
     "cut false s n = done (take s n, drop s n)", "split-inv-at"),
    ("right-half-too-long", "Views", "drop s n = narrow s n (s.len - n)", "drop s n = narrow s n s.len",
     "split-lengths"),
    ("left-half-shifted", "Views", "take s n = narrow s 0 n", "take s n = narrow s 1 n",
     "split-left-index"),
    ("overlap-granted", "Views", "pair-if false s t = fault m-overlap", "pair-if false s t = done (s, t)",
     "granted"),
    ("copy-into-source", "Copy", "bind (get h s k) λ x. bind (set h t k x) λ next.",
     "bind (get h s k) λ x. bind (set h s k x) λ next.",
     "copy-inv"),
    ("release-frees-statics", "Model",
     "bind (open-block h a) λ b. bind (not-readonly b.readonly) λ r. retire h a b r",
     "bind (open-block h a) λ b. retire h a b true", "release-inv"),
    ("store-outside-frame", "Steps", "untouched c (i-store p x) r = aimed-elsewhere (target c p) r",
     "untouched c (i-store p x) r = true", "framed"),
    ("allocation-outside-frame", "Steps",
     "untouched c (i-alloc dst element) r = not (eqb r.alloc (length c.mem.blocks))",
     "untouched c (i-alloc dst element) r = true", "framed"),
    ("invariant-ignores-mode", "Steps", "static-block (done b) = b.live && b.readonly",
     "static-block (done b) = b.live", "static-of"),
]


def mutant_controls(work):
    """Each wrong memory must be refused at its theorem; the unchanged copy passes."""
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
        found = refusals(build)
        # A mutant that does not parse or resolve would be no evidence.
        broken = [k for k, kind in found.items() if kind in ("Scope", "Layout", "Parse")]
        if build.returncode != 1 or broken or not any(n == by for _, n in found):
            fail(f"mutant {name} was not refused at {by}: {found}", build.stdout)
        kind = next(kind for (_, n), kind in found.items() if n == by)
        print(f"  mutant {name:26} refused at {by}: {kind}")
    return len(MUTANTS)


# ------------------------------------------------------------- core tampering

# (name, exact core text, replacement)
TAMPERS = [
    ("boolean", '"std.Bool.true"', '"std.Bool.false"'),
    ("dead-code", '"Heap.Model.m-dead"', '"Heap.Model.m-shared"'),
    ("read-only-code", '"Heap.Model.m-read-only"', '"Heap.Model.m-bounds"'),
    ("write-to-read", '"Heap.Examples.work"', '"Heap.Examples.sample"'),
    ("literal", "(\\nat 99)", "(\\nat 98)"),
    ("premise", '"Heap.Laws.write-frame"', '"Heap.Laws.read-after-write"'),
]


def core_controls(work, project, cache):
    """Print a true module to core text; both kernels accept it, not a tampered one."""
    printed = subprocess.run(["antt", "print", "src/Reason_facts.antt"], cwd=project, text=True,
                             env=dict(os.environ, ANTT_CACHE_DIR=str(cache)),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if printed.returncode:
        fail("antt print", printed.stderr)
    inputs = mkdir(work / "core-inputs")
    for artifact in cache.glob("*.oantt"):
        if artifact.name not in ("Cases.Reason_facts.oantt", "Cases.oantt") \
                and not artifact.name.startswith("Cases.Claim_"):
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
    facts, fact_names, fact_claims = claim_modules()
    runs, run_names, run_claims = tampered_runs()
    modules = {**facts, **runs}
    positive = {k: v for k, v in modules.items() if k.startswith("Reason")}
    negative = {k: v for k, v in modules.items() if k.startswith("Claim")}
    names = fact_names + run_names

    true_project = make_project(mkdir(work / "true"), positive)
    true_cache = work / "true-cache"
    build = antt(true_project, true_cache)
    if not accepted(build) or "warning:" in build.stdout:
        fail("the positive twins are not all admitted", build.stdout)
    replayed(true_cache, names)
    print(f"  {len(names)} positive twins admitted and replayed in both kernels, axioms: none")

    false_project = make_project(mkdir(work / "false"), negative)
    refuted(antt(false_project, work / "false-cache"), fact_claims + run_claims)
    print(f"  {len(fact_claims) + len(run_claims)} false statements refused by antt as TypeMismatch")

    groups = {"false-access": len(FACTS), "missing-premise": len(PREMISES),
              "tampered-run": len(run_claims)}
    groups["source-mutant"] = mutant_controls(work)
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
