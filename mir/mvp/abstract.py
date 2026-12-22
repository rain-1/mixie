"""Run a Words analyzer and certify its returned executable against AIAnalyze."""
import argparse
import json
import os
from pathlib import Path
import tempfile

import backend
import bootstrap
import frame_tests
import mir_front
import reflect
from compile import HEADER, HERE, MIR, certificate, recheck
from frontend import need
from stage import reject, reject_proof

DEST = MIR.parent / "out/abstract"
PRE = HEADER + """use Mixer.MIRSearch as Search
use Mixer.AIProgram as AI
use Mixer.AIChain as Chain
from RattleMachine.Machine use State
use Mixer.ReflectCodec as Codec
use Mixer.ReflectCheck as Check
from Prim.Native.Nat use ℕ
from std.Option use some, none
from std.Path use ap
"""

SOURCE = """
pub accepted : Check.valid source ≡ true
accepted = refl

abbrev pub image : Codec.Stream
image = Codec.encode source
"""
TARGET = """
abbrev program : Pipeline.Module
program = elim (Check.decode returned) [ some ps ↦ ps | none ↦ [] ]

pub decoded : Check.decode returned ≡ some program
decoded = refl

abbrev input : List Function
input = Pipeline.original program

abbrev pub bodies : List Body
bodies = Pipeline.bodies program

abbrev pub slots : List ℕ
slots = map (λ a. a.0) program
"""
CHECK = """
pub one-bit : Search.optimize budget (Pipeline.compiled source) ≡ output
one-bit = refl

pub matches : map (AI.pass budget) (Pipeline.compiled source) ≡ output
matches = refl

pub checked : AI.Checked budget supplied returned
checked = record { before = source; after = program;
   source = ap Check.decode fed ∙ Check.complete source accepted; result = decoded;
   matches = matches ∙ sym exact }

pub optimized : Same (AI.load supplied) (AI.load returned)
optimized = AI.install budget supplied returned checked

pub same-states : (a b : State) →
    (Chain.Runs supplied a b → Chain.Runs returned a b) ×
    (Chain.Runs returned a b → Chain.Runs supplied a b)
same-states = Chain.replay budget supplied returned checked
"""


FRAME_IMPORTS = """use Mixer.MIREmit as Emit
use Mixer.MIRRetry as Retry
use Mixer.MIRSkip as Skip
from native.List use get_elem?
from std.Option use some as present
use Mixer.FrameOps as Frames
use Mixer.FrameChecks as FrameChecks
"""
FRAMES = """
pub emit-link : get_elem? output 1 ≡ present Emit.code
emit-link = refl

pub skip-link : get_elem? output 2 ≡ present Skip.code
skip-link = refl

pub frame-links : Frames.Linked output
frame-links = record { clear = refl; clone = refl; merge = refl }

pub frame-contracts : Frames.Verified output
frame-contracts = Frames.verified output frame-links

pub frame-example : FrameChecks.Example output frame-contracts
frame-example = FrameChecks.example output frame-contracts
"""


def build(dest, text, env, verify=True, fixed=False, analyzer=False, mir=False):
    if analyzer:
        text = FRAME_IMPORTS + text
    lib = reflect.prepare(dest, text + TARGET, env)
    trees = backend.decode(reflect.normal(lib, "bodies", env))
    layout = [(int(n), None) for n in backend.decode(reflect.normal(lib, "slots", env))]
    need(len(layout) == len(trees) > 0, "missing decoded functions")
    proof = lib.read_text() + certificate(layout, trees) + (CHECK if verify else "")
    if mir:
        proof += mir_front.INSTALL
    if analyzer:
        proof += FRAMES
    if fixed:
        proof += """
pub fixed : map (AI.pass budget) output ≡ output
fixed = refl
"""
    if analyzer and mir:
        proof += """
pub retry-link : Retry.Linked output
retry-link = (refl, refl, refl)
"""
    lib.write_text(proof)
    reflect.check(lib, env)
    return bootstrap.native(dest, layout, trees)


def prepare(dest, name, source, env):
    text = PRE + "abbrev source : Pipeline.Module\nsource = " + reflect.module(source) + "\n" + SOURCE
    lib = reflect.prepare(dest / (name + "-source"), text, env)
    words = list(map(int, backend.decode(reflect.normal(lib, "image", env))))
    text += reflect.returned(words).replace("returned", "supplied")
    text += "pub fed : supplied ≡ image\nfed = refl\n"
    return text, words


def optimize(fn, words, budget):
    need(0 < len(words) <= 16000, "analyzer input capacity")
    mem = (bootstrap.Word * 65536)()
    mem[32768:] = [0xA55A] * 32768
    mem[1:len(words) + 1] = words
    root = fn(mem, len(words), budget)
    need(mem[1:len(words) + 1] == words, "input mutated")
    need(32768 <= root < 65536, f"invalid result {root}, status {mem[16387]}")
    return mem[root:], mem[16388], mem[16389]


def examples():
    def read(name):
        return (HERE / "abstract" / (name + ".word")).read_text()
    join, loop = read("join"), read("loop")
    yield "nested", read("nested"), 3, 3, [(0, 0, 2), (0, 1, 2), (1, 0, 1), (1, 1, 1)]
    yield "agree", join, 3, 1, [(0, 5, 6), (9, 5, 6)]
    yield "disagree", join.replace("else:\n        k = 7", "else:\n        k = 8"), 3, 2, [(0, 5, 6), (9, 5, 104)]
    yield "changing", loop, 3, 1, [(0, 2, 2), (1, 2, 3), (3, 2, 23)]
    yield "exhausted", loop, 1, 1, [(3, 2, 23)]
    stable = loop.replace("k = 8", "k = 7")
    yield "stable", stable, 3, 0, [(0, 2, 2), (3, 2, 5)]
    yield "zero", stable, 0, 1, [(3, 2, 5)]
    yield "effects", read("effects"), 3, 2, [(0, 7, 10), (6, 6, 11), (8, 3, 4)]
    yield "dead", read("dead"), 3, 1, [(0, 13, 13), (1, 13, 26), (3, 2**64 - 1, 2**64 - 2)]
    yield "early", read("early"), 3, 0, [(5, 6, 5), (9, 6, 9)]
    yield "guard", read("guard"), 3, 0, [(6, 7, 1), (12, 0, 2)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--mir", type=Path, help="AnTT expression of type List Function")
    inputs.add_argument("--source", type=Path, help="analyze a Words file instead of the regression suite")
    parser.add_argument("--budget", type=int, default=3, choices=range(17), help="trials per client loop")
    args = parser.parse_args()
    root = DEST / "custom" if args.source or args.mir else DEST
    report = root / "report.txt"
    published = root / "verified.json"
    residual = root / "optimized.mir"
    # Allow a second pass over the last verified output.
    mir_text = args.mir.read_text() if args.mir else None
    residual.unlink(missing_ok=True)
    published.unlink(missing_ok=True)
    report.unlink(missing_ok=True)
    lines = []
    projects = []
    conclusions = ["Mixer.FrameRep.valid", "Mixer.FrameJoin.stable", "Mixer.FrameOps.verified",
                   "Mixer.FrameArena.physical", "Mixer.FrameChecks.twice", "Mixer.MIRRetry.decide",
                   "Mixer.MIRRetry.exhaust", "Mixer.MIRSearch.states"]

    def frame_proofs(dest):
        conclusions.extend(bootstrap.proof_names(dest, ["emit-link", "skip-link", "frame-links", "frame-contracts", "frame-example"]))

    def log(message):
        lines.append(message)
        print(message, flush=True)

    def verify_image(name, text, budget, result, env, *, mir=False):
        dest = root / name
        proof = f"abbrev budget : ℕ\nbudget = {budget}\n"
        fixed = name in ("self", "quiet")
        fn = build(dest, text + proof + reflect.returned(result), env, fixed=fixed, analyzer=fixed, mir=mir)
        if mir:
            conclusions.extend(bootstrap.proof_names(dest, mir_front.THEOREMS))
        if fixed:
            frame_proofs(dest)
            conclusions.extend(bootstrap.proof_names(dest, ["fixed"]))
        projects.append(dest)
        conclusions.extend(bootstrap.proof_names(dest, ["fed", "decoded", "one-bit", "matches", "checked", "optimized", "same-states"]))
        return fn

    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        code = (HERE / "analyze.word").read_text()
        src, image = prepare(root, "analyzer", code, env)
        seed = build(root / "seed", src + "abbrev returned : Codec.Stream\nreturned = image\n", env, verify=False, analyzer=True)
        frame_proofs(root / "seed")
        projects.append(root / "seed")
        for size, limit in ((16001, 3), (1, 17)):
            arena = (bootstrap.Word * 65536)()
            need(seed(arena, size, limit) == 0 and not any(arena), "limits should fail before writes")
        # For self-application start again at the actual residual MIR.
        src, recovered = mir_front.prepare(root / "import-self", PRE, SOURCE,
                                           mir_front.table(root / "seed"), env)
        need(recovered == image, "analyzer MIR did not recover its canonical image")
        result, rounds, misses = optimize(seed, recovered, 3)
        need(result.count(1) + 1 == image.count(1) and not misses, "profiling decision survived")
        engine = verify_image("self", src, 3, result, env, mir=True)
        conclusions.extend(bootstrap.proof_names(root / "self", ["retry-link"]))
        need(optimize(engine, image, 3) == (result, rounds, misses), "self-application disagreed")
        need(optimize(engine, result, 3)[0] == result, "second pass changed the installed analyzer")
        log(f"Analyzer {len(image)} -> {len(result)} words, {image.count(1)} -> {result.count(1)} branches, "
            f"{rounds} rounds. Rebuilt analyzer reached a syntax fixed point.")
        if args.source or args.mir:
            if args.mir:
                text, words = mir_front.prepare(root / "import-client", PRE, SOURCE, mir_text, env)
            else:
                text, words = prepare(root, "client", args.source.read_text(), env)
            after, rounds, misses = optimize(engine, words, args.budget)
            verify_image("client", text, args.budget, after, env, mir=bool(args.mir))
            recheck(cache, projects, include=conclusions, step_limit=reflect.LIMIT)
            log(f"{args.source or args.mir}: {words.count(1)} -> {after.count(1)} branches, "
                f"{rounds} rounds, {misses} fallbacks")
            published.write_text(json.dumps({"input": words, "output": after, "budget": args.budget}) + "\n")
            report.write_text("\n".join(lines) + "\n")
            residual.write_text(mir_front.table(root / "client") + "\n")
            print(residual)
            print(published)
            return
        # Fix the same option the other way. Analyzing this version must
        # also remove the stores, and retain every analysis decision.
        quiet = code.replace("metrics = 1", "metrics = 0")
        qsrc, qwords = prepare(root, "quiet", quiet, env)
        qr, _, _ = optimize(engine, qwords, 3)
        need(len(qr) < len(qwords) and qr.count(1) + 1 == qwords.count(1), "profiling not removed")
        silent = verify_image("quiet", qsrc, 3, qr, env)
        quiet_run = optimize(silent, image, 3)
        need(quiet_run == (result, 0, 0), "disabled profiling changed optimization")
        log(f"Metrics off: {len(qwords)} -> {len(qr)} words. Same self-output with no counter updates.")
        cases = sum(frame_tests.exercise(root / name) for name in ("seed", "self", "quiet"))
        log(f"Frame routines linked in three analyzers, {cases} native executions checked.")
        for name, source, fuel, branches, tests in examples():
            text, words = prepare(root, name, source, env)
            after, rounds, misses = optimize(engine, words, fuel)
            need((after, rounds, misses) == optimize(seed, words, fuel), f"{name}: analyzer disagreement")
            need(optimize(silent, words, fuel) == (after, 0, misses), f"{name}: profiling affected result")
            need(after.count(1) == branches, f"{name}: unexpected residual branch count")
            need(misses == int(name in ("zero", "exhausted")), f"{name}: incorrect exhaustion")
            if name in ("changing", "exhausted", "zero", "disagree", "nested"):
                need(after == words, f"{name}: unexpected rewrite")
            if name == "nested":
                checks = sum(frame_tests.branches(fn, words) for fn in (seed, engine, silent))
                log(f"Nested branches passed {checks} dirty-arena tests across three analyzers.")
            if name == "changing":
                need(rounds >= 2, "loop never reconsidered the back edge")
            client = verify_image(name, text, fuel, after, env)
            for x, y, expected in tests:
                mem = (bootstrap.Word * 65536)()
                need(client(mem, x, y) == expected, f"{name}: incorrect result")
                if name == "early":
                    need(mem[0] == 0, "store after return")
                if name == "effects":
                    need(mem[10] == y, "lost callee store")
            log(f"{name}: {words.count(1)} -> {branches} branches, {rounds} rounds, "
                f"{misses} fallbacks, {len(tests)} executions")
        for name, text, words in mir_front.regressions(root, PRE, SOURCE, env):
            after, _, _ = optimize(engine, words, 3)
            fn = verify_image("mir-" + name, text, 3, after, env, mir=True)
            mem = (bootstrap.Word * 65536)()
            if name == "join":
                need(after.count(1) == 0 and words.count(1) == 1, "MIR branch survived")
                for y in (0, 7, 2**64 - 1):
                    need(fn(mem, 4, y) == (y + 1) % 2**64, "MIR arithmetic mismatch")
            else:
                need(fn(mem, 6, 42) == 42 and mem[1:7] == [42] * 6 and mem[7] == 0,
                     "MIR recursive store mismatch")
            log(f"Imported MIR {name}: {words.count(1)} -> {after.count(1)} branches")
        # Exercise the actual evaluator as a larger, unchanged client.
        text, words = prepare(root, "mixie", (HERE / "mixie.word").read_text(), env)
        after, _, _ = optimize(engine, words, 3)
        evaluator = verify_image("mixie", text, 3, after, env)
        reflect.evaluator_test(evaluator)
        log(f"Six-function evaluator: {len(words)} -> {len(after)} words, returned pair(11, 11).")
        recheck(cache, projects, include=(*conclusions, "Mixer.AIAnalyze.exact", "Mixer.AIAnalyze.checked",
            "Mixer.AIProgram.correct", "Mixer.AIProgram.install", "Mixer.AIProgram.entries",
            "Mixer.AILoop.invariant"), step_limit=reflect.LIMIT)
        # Rejected declarations leave incomplete modules in the AnTT cache.
        # Run negative tests only after both kernels check the whole cache.
        mir_front.negative_tests(PRE, SOURCE, env)
        # Test linkage by itself. Keep all other output theorems out of this project.
        table = (root / "seed/src/Lib.antt").read_text().split("abbrev pub output :")[1].split("pub supported :")[0]
        link = FRAME_IMPORTS + HEADER + "abbrev pub output :" + table + FRAMES
        reject(link, "binary ne (int u64) (copy 16) (copy 17)", "binary eq (int u64) (copy 16) (copy 17)",
               "frame-links", env)
        mutations = (MIR / "src/AIChecks.antt").read_text()
        reject(mutations, "A.edges seven seven eight ≡ false", "A.edges seven seven eight ≡ true", "changed", env)
        reject(mutations, "A.edges seven eight eight ≡ false", "A.edges seven eight eight ≡ true", "invented", env)
        reject(mutations, "set (inspect yes)", "set yes", "folded", env)
        # Replacing the returned table with the unchanged source is a
        # semantics-preserving cheat. The agreement obligation rejects it.
        bad = (root / "agree/src/Lib.antt").read_text()
        reject(bad, "map (AI.pass budget) (Pipeline.compiled source) ≡ output",
               "map (AI.pass budget) (Pipeline.compiled source) ≡ Pipeline.compiled source", "matches", env)
        # Give the disagreement client the other client's fully formed
        # certificate and returned program. Its own input proof still holds.
        other = (root / "disagree/src/Lib.antt").read_text()
        cut = "abbrev returned :"
        reject_proof(other[:other.index(cut)] + bad[bad.index(cut):], "matches", env)
        report.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
