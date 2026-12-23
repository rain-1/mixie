"""Fresh dual-kernel replay, mutation checks and execution comparisons."""

from collections import Counter
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from types import MappingProxyType


PROJECT = Path(__file__).resolve().parent
WORKTREE = PROJECT.parents[2]
BIN = WORKTREE.parent / "rattle/antt/target/release"
OUT = WORKTREE / "out/sol/certificates"
CLAIMS = {
    "Layout": ("slot", "fixed", "private", "earlier"),
    "Shape": ("parse",),
    "Propose": ("propose", "input-edges", "source-edges", "emit"),
    "Recursive": ("run", "checked"),
    "Install": ("exact-proposal", "verify", "stable", "optimize", "fallback-same", "returning"),
    "Challenges": ("value", "fits", "accepted", "contract"),
    "Renamed": ("accepted", "selected", "formerly-rejected", "contract"),
    "Novel": ("accepted", "selected", "formerly-rejected", "contract",
              "sample", "sample-fits", "singleton-overflow", "final-overflow"),
    "Mutations": ("control", "schedule-alone", "structural-rejections", "rejected", "fallback",
                  "arithmetic-counterexample", "arithmetic-refutes"),
    "Runtime": ("bodies", "layouts"),
}
IMPORTED = ("Mixer.DP.collect", "Mixer.DP.analyze", "SolSuffixRule.Rolling.checked")
NEGATIVE = {
    "bad-seed-certificate",
    "bad-source-arithmetic",
    "bad-target-arithmetic",
    "changed-emitted-table",
    "overwrite-rolling-answer",
    "swapped-edges",
    "unbound-source-edges",
}
MUTANT = """\
use SolCertificates.Layout as L
use SolCertificates.Novel as N
use SolCertificates.Mutations as M
use SolCertificates.Propose as P
use SolCertificates.Recursive as Src
use Mixer.DP as DP
from Mixer.DPArray use emit
from Mixer.DPScalar use Scratch
from Mixer.Words use word, imm
from Prim.Native.Nat use ℕ
from RattleLanguage.Syntax use Function, Body
from std.List use List, [], ◌∷◌
from std.Option use some, none
from std.Path use refl, ◌≡◌

abbrev seed : List Function → ℕ
seed fs = elim (P.propose fs) [ some p ↦ p.seed | none ↦ 0 ]

pub bad-seed-certificate : seed M.wrong-seed ≡ N.spec.empty
bad-seed-certificate = refl

pub bad-source-arithmetic : Src.Scores N.spec L.canonical N.one M.wrong-score
bad-source-arithmetic = Src.from-rule N.spec N.rule

abbrev score : List Function → Body
score fs = elim (P.propose fs) [ some p ↦ P.many p | none ↦ N.many ]

pub bad-target-arithmetic : score M.wrong-arithmetic ≡ N.rule.many
bad-target-arithmetic = refl

pub changed-emitted-table : N.installed.table ≡ emit (imm 8) N.one N.many
changed-emitted-table = refl

pub overwrite-rolling-answer : Scratch 9 word
overwrite-rolling-answer = refl

pub swapped-edges : P.collect-source N.source ≡ some [
    (DP.shift 1 2 0, DP.shift 2 0 2), (DP.shift 1 1 0, DP.shift 2 0 1) ]
swapped-edges = refl

pub unbound-source-edges : P.collect-source M.child-offset ≡ some P.suffix-edges
unbound-source-edges = refl
"""


def run(command, env):
    return subprocess.run(command, cwd=WORKTREE, text=True, capture_output=True, env=env)


def surface(out, env):
    command = [BIN / "antt", "check", (PROJECT / "src").relative_to(WORKTREE)]
    result = run(command, env)
    output = result.stdout + result.stderr
    (out / "surface.txt").write_text(output)
    print(output, end="", flush=True)
    result.check_returncode()
    for module in (PROJECT / "src").glob("*.antt"):
        path = re.escape(str(module.relative_to(WORKTREE)))
        if not re.search(rf"^{path}: \d+ declaration\(s\) admitted, 0 rejected, 0 with holes$",
                         output, re.MULTILINE):
            raise SystemExit(f"Missing fresh elaboration for {module.name}.")


def replay(out, cache, env):
    claims = {f"SolCertificates.{module}.{name}" for module, names in CLAIMS.items()
              for name in names} | set(IMPORTED)
    flags = [arg for name in sorted(claims) for arg in ("--show", name)]
    # Report each claim without expanding large proof terms for display.
    command = [BIN / "antt-core", "--kernel", "both", "--hashes", "--allow-native-ext",
               "nat,char,string", "-j", "3", *flags, cache]
    reports = {}
    summary = []
    with (out / "kernel-errors.txt").open("w") as errors:
        with subprocess.Popen(command, cwd=WORKTREE, env=env, text=True, stdout=subprocess.PIPE,
                              stderr=errors) as process:
            previous = ""
            for line in process.stdout:
                if line.startswith("-- it rests on "):
                    match = re.search(r'"([^"]+)"', previous)
                    if match and match[1] in claims:
                        reports[match[1]] = line.removeprefix("-- ").rstrip()
                elif line.startswith(("kernel:", "checked:", "native extensions enabled:")):
                    summary.append(line.rstrip())
                previous = line
            status = process.wait()
    summary.extend(f"{name} {reports[name]}" for name in sorted(reports))
    text = "\n".join(summary) + "\n"
    (out / "proofs.txt").write_text(text)
    print(text, end="", flush=True)
    if status or not {"kernel: new", "kernel: proved"} <= set(summary):
        raise SystemExit(f"Dual-kernel replay failed. See {out / 'kernel-errors.txt'}.")
    missing = claims - reports.keys()
    with_axioms = {name for name, line in reports.items() if not line.endswith("; axioms: none")}
    if missing or with_axioms:
        raise SystemExit(f"Missing dependency reports: {sorted(missing)}. "
                         f"Reports with axioms: {sorted(with_axioms)}.")
    print(f"Both kernels checked {len(claims)} named declarations with zero axioms.", flush=True)


def reject_mutations(out, env):
    project = out / "negative"
    config = json.loads((PROJECT / "antt-project.json").read_text())
    config["name"] = "SolCertificateMutation"
    config["mounts"] = {name: str((PROJECT / path).resolve())
                        for name, path in config["mounts"].items()}
    config["mounts"]["SolCertificates"] = str(PROJECT)
    mutant = project / "src/Lib.antt"
    mutant.parent.mkdir(parents=True)
    (project / "antt-project.json").write_text(json.dumps(config))
    mutant.write_text(MUTANT)
    result = run([BIN / "antt", "check", mutant], env)
    output = result.stdout + result.stderr
    (out / "mutations.txt").write_text(output)
    rejected = set(re.findall(r"TypeMismatch: in `([^`]+)`", output))
    if (result.returncode != 1 or rejected != NEGATIVE
            or f", {len(NEGATIVE)} rejected, 0 with holes" not in output):
        raise SystemExit(f"Expected only the specified type mismatches.\n{output}")
    print(f"Rejected proof mutations: {', '.join(sorted(rejected))}.", flush=True)


def nonadjacent(xs):
    return max(sum(xs[i] for i in range(len(xs)) if mask & (1 << i))
               for mask in range(1 << len(xs)) if not mask & (mask << 1))


def novel(xs):
    match xs:
        case ():
            return 7
        case (x,):
            return 2 * x + 1
        case (x, y, *_):
            return novel(xs[1:]) + x + novel(xs[2:]) + y


def execution(out, env):
    sys.path.insert(0, str(WORKTREE / "mir/mvp"))
    import backend
    import bootstrap
    import reflect
    import tree_machine

    mod = PROJECT / "src/Runtime.antt"
    bodies = backend.decode(reflect.normal(mod, "bodies", env))
    layouts = backend.decode(reflect.normal(mod, "layouts", env))
    tests = [
        ("renamed", nonadjacent, [(tree_machine.MASK,), (tree_machine.MASK - 1, 0, 1)]),
        ("novel", novel, [((tree_machine.MASK - 1) // 2,), (tree_machine.MASK - 8, 0)]),
    ]
    variants = ("renamed-source", "renamed-installed", "novel-source", "novel-installed",
                "arithmetic-fallback")
    programs = []
    for variant, trees, slots in zip(variants, bodies, layouts, strict=True):
        dest = out / variant
        dest.mkdir()
        program = [(int(slot), None) for slot in slots]
        dest.joinpath("body.antt").write_text(backend.term(trees) + "\n")
        programs.append((trees, tree_machine.interpreter(trees),
                         bootstrap.native(dest, program, trees)))

    words = bootstrap.Word * 65536
    total = 0
    log = []
    for case, (name, oracle, high_words) in enumerate(tests):
        pair = programs[2 * case:2 * case + 2]
        arena = words(*(i + 11 for i in range(65536)))
        inputs = itertools.chain((xs for n in range(6)
                                  for xs in itertools.product(range(4), repeat=n)), high_words)
        count = 0
        for xs in inputs:
            answer = oracle(xs)
            for offset in (0, 127, 65536 - len(xs)):
                arena[offset:offset + len(xs)] = xs
                initial = bytes(arena)
                region = MappingProxyType(dict(enumerate(xs, offset)))
                for _, interpret, native in pair:
                    if interpret(region, offset, len(xs)) != answer:
                        raise SystemExit(f"Interpreted {name} disagreed at {(offset, xs)}.")
                    if native(arena, offset, len(xs)) != answer or bytes(arena) != initial:
                        raise SystemExit(f"Native {name} disagreed at {(offset, xs)}.")
                count += 1
        total += count

        sample = (3, 4, 5, 0, 1, 2, 3, 0, 1)
        traces = [Counter(), Counter()]
        for (trees, _, _), trace in zip(pair, traces, strict=True):
            result = tree_machine.interpreter(trees, counts=trace)(sample, 0, len(sample))
            if result != oracle(sample):
                raise SystemExit(f"Worked sample disagreed for {name}.")
        src, dst = traces
        if not src["call"] or dst["call"] or dst.total() >= src.total():
            raise SystemExit(f"Expected a call-free rolling scan for {name}.")
        log.append(f"{name}: {count:,} input/offset pairs, "
                   f"sample calls {src['call']} → {dst['call']}, "
                   f"statements {src.total()} → {dst.total()}.")
    log.append(f"{total:,} input/offset pairs matched the independent oracles "
               "through both MIR tables in both engines.")
    _, interpret, native = programs[-1]
    xs = (0, 0)
    arena = words()
    initial = bytes(arena)
    expected = novel(xs)
    interpreted = interpret(xs, 0, len(xs))
    compiled = native(arena, 0, len(xs))
    if (expected, interpreted, compiled) != (8, 7, 7) or bytes(arena) != initial:
        raise SystemExit("Expected the arithmetic fallback to return 7 on [0, 0] "
                         f"with the arena unchanged. Got {interpreted=} and {compiled=}, "
                         f"with the stated score {expected}.")
    log.append(f"Arithmetic fallback on [0, 0]: interpreter {interpreted}, "
               f"GCC {compiled}, stated score {expected}, arena unchanged.")
    text = "\n".join(log) + "\n"
    (out / "runtime.txt").write_text(text)
    print(text, end="", flush=True)


def main():
    start = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="run-", dir=OUT))
    print(f"Run reports: {out}", flush=True)
    with tempfile.TemporaryDirectory(prefix="caches-", dir=out) as work:
        cache, probe = Path(work) / "replay", Path(work) / "negative"
        cache.mkdir()
        probe.mkdir()
        env = dict(os.environ, ANTT_CACHE_DIR=str(cache), PATH=f"{BIN}{os.pathsep}{os.environ['PATH']}")
        surface(out, env)
        replay(out, cache, env)
        reject_mutations(out, dict(env, ANTT_CACHE_DIR=str(probe)))
        execution(out, env)
    print(f"Passed in {time.perf_counter() - start:.2f}s.", flush=True)


if __name__ == "__main__":
    main()
