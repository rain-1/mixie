#!/usr/bin/env python3
"""Fresh dual-kernel replay and execution of the exported analyzer MIR."""

import ctypes
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
PROJECT = Path(__file__).resolve().parent
TOOLS = ROOT.parent / "rattle" / "antt" / "target" / "release"
PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
CAPACITY = 12
OFFSET_LIMIT = 1 << 32
U64 = ctypes.c_uint64
sys.path.insert(0, str(ROOT / "mir" / "mvp"))
from backend import Render, decode

CLAIMS = {
    "Machine": ["body-law", "executes", "well-formed", "entry"],
    "Circuit": ["lowered", "agrees"],
    "Reference": ["packed"],
    "Policy": ["edge-law", "agrees", "step-digit"],
    "Facts": ["plus", "minus", "class-law", "on-overflow", "on-result"],
    "Legacy": ["agrees"],
    "Simulation": ["reference", "universal"],
    "Codec": ["admitted", "tape-agreement", "function-agreement", "over-budget", "entry-agreement", "event-agreement", "reference-agreement",
        "admitted-agreement", "return-agreement", "decoded-agreement"],
    "TapeProof": ["growth", "keeps", "count-law", "within-capacity", "finish-order"],
    "Source": ["collection", "collected"],
    "Agreement": ["fit-witness", "selector", "plan-code", "plan", "result-code", "entry", "executes",
                  "admitted-agreement", "admitted-entry", "over-events", "over-affine"],
    "Examples": [
        "paths-plan", "delannoy-plan", "suffix-plan", "dropped-at-join", "loop-barrier",
        "store-barrier", "load-unknown", "foreign-barrier", "offset-excess", "largest-offset",
        "literal-excess", "exact-capacity", "one-over", "legacy-paths", "legacy-delannoy",
        "legacy-suffix", "legacy-join", "legacy-loop", "legacy-store", "corpus-exact",
        "arm-admitted", "loop-admitted", "store-admitted", "wide-grid-admitted",
        "arm-plan", "overwritten-call", "wide-grid-budget", "wide-grid-dp", "arm-dp", "loop-dp", "store-dp",
    ],
}
FIXTURES = {
    "paths": 2, "delannoy": 3, "suffix": 1, "join": 0, "loop": 4, "store": 4,
    "load": 0, "foreign": 4, "offset overflow": 5, "max offset": 0,
    "literal overflow": 5, "empty": 0,
    "independent branch arms": 2, "call overwrites input": 0, "wide literal before grid": 5,
}
PATTERNS = {
    ((1, -1), (2, -2)): 1,
    ((-1, 0), (0, -1)): 2,
    ((-1, 0), (0, -1), (-1, -1)): 3,
}


def require(condition, why):
    if not condition:
        raise RuntimeError(why)


def capture(path, command, env=None, ok=0):
    started = perf_counter()
    result = subprocess.run(command, cwd=ROOT, env=env, text=True, capture_output=True)
    path.write_text(result.stdout)
    path.with_suffix(path.suffix + ".stderr").write_text(result.stderr)
    require(result.returncode == ok, f"{command[0]} returned {result.returncode}. See {path}")
    return result.stdout, perf_counter() - started


def oracle(packet):
    """Signed affine values and an ordered edge list, independent of the circuit."""
    count, *words = packet
    capacity = len(words) // 4
    if count > capacity:
        return 5
    facts = [None, ("x", 0, 0), ("y", 0, 0)]
    edges = []
    barrier = False
    for opcode, left, right, literal in zip(words[::4], words[1::4], words[2::4], words[3::4]):
        a = facts[left] if left < len(facts) else None
        b = facts[right] if right < len(facts) else None
        result = None
        if opcode == 1:
            if literal >= OFFSET_LIMIT:
                return 5
            result = ("literal", literal, 0)
        elif opcode == 2:
            result = a
        elif opcode in (3, 4) and a and a[0] in ("x", "y") and b and b[0] == "literal":
            tag, up, down = a
            up += b[1] if opcode == 3 else 0
            down += b[1] if opcode == 4 else 0
            if max(up, down) >= OFFSET_LIMIT:
                return 5
            result = (tag, up, down)
        elif opcode == 5:
            edge = None
            if a and a[0] == "x" and b and b[0] == "y":
                edge = (a[1] - a[2], b[1] - b[2])
            edges.append(edge)
        elif opcode >= 7:
            barrier = True
        facts.append(result)
    return 4 if barrier else PATTERNS.get(tuple(edges), 0)


class ArrayRender(Render):
    """Reuse the Mixie MIR renderer with the circuit's word-register ABI."""

    def reg(self, i):
        return f"r[{int(i)}]"


def render(destination, body, mutate=False):
    lines = ArrayRender().body(body)
    if mutate:
        changed = sum(" + " in line for line in lines)
        require(changed > 0, "No arithmetic instructions to mutate")
        lines = [line.replace(" + ", " - ") for line in lines]
    destination.write_text("#include <stdint.h>\nuint64_t analyze(uint64_t *r) {\n"
                           + "\n".join(lines) + "\n}\n")
    return len(lines)


def packet_runner(path, width):
    executable = ctypes.CDLL(str(path))
    executable.analyze.argtypes = [ctypes.POINTER(U64)]
    executable.analyze.restype = U64
    array = U64 * (width + 1)

    def invoke(packet):
        require(len(packet) <= width, "Packet does not fit the MIR word parameters")
        return executable.analyze(array(0, *packet))

    return invoke


def mirror(output):
    """Use a separate project and cache for rejection tests."""
    project = output / "project"
    shutil.copytree(PROJECT / "src", project / "src")
    config = json.loads((PROJECT / "antt-project.json").read_text())
    config["mounts"] = {name: str((PROJECT / folder).resolve()) for name, folder in config["mounts"].items()}
    (project / "antt-project.json").write_text(json.dumps(config))
    return project


def reject(output, file, before, after, claim):
    output.mkdir()
    project = mirror(output)
    source = project / "src" / file
    text = source.read_text()
    require(text.count(before) == 1, f"Ambiguous mutation in {file}")
    source.write_text(text.replace(before, after))
    env = dict(os.environ, ANTT_CACHE_DIR=str(output / "cache"))
    path = output / "rejection.log"
    capture(path, [TOOLS / "antt", "check", "-j", "3", project / "src"], env, ok=1)
    diagnostics = path.read_text() + path.with_suffix(".log.stderr").read_text()
    require(re.search(rf"(TypeMismatch|RewriteNoOccurrence): in `{claim}`", diagnostics),
            f"Mutation did not reject at {claim}. See {path}")
    print(f"Rejected {output.name} at {claim}", flush=True)


def build(output, name, body, width, mutate=False):
    source = output / f"{name}.c"
    lines = render(source, body, mutate)
    library = output / f"{name}.so"
    capture(output / f"{name}-gcc.log",
            ["gcc", "-O0", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared", source, "-o", library])
    return packet_runner(library, width), lines


def replay_kernel(run, env, names):
    shows = [value for name in names for value in ("--show", name)]
    core, kernel = capture(run / "core.log", [TOOLS / "antt-core", "--kernel", "both",
        "--allow-native-ext", "nat,char,string", "-j", "3", *shows, env["ANTT_CACHE_DIR"]], env)
    deps = re.findall(r'^"([^"]+)" : [^\n]*\n(-- it rests on [^\n]*)$', core, re.MULTILINE)
    require([name for name, _ in deps] == names and all(report.endswith("; axioms: none") for _, report in deps),
            "Missing named proof dependency report or unexpected axioms")
    require({"kernel: new", "kernel: proved", "passed"} <= set(core.splitlines()),
            "Missing dual-kernel pass verdict")
    return kernel


def check_rattle(run):
    rev, _ = capture(run / "rattle-revision.txt", ["git", "-C", "../rattle", "rev-parse", "HEAD"])
    status, _ = capture(run / "rattle-status.txt", ["git", "-C", "../rattle", "status", "--porcelain"])
    require(rev.strip() == PIN and not status, "Expected the clean pinned sibling Rattle")


def main():
    run = Path(tempfile.mkdtemp(prefix="run-", dir=(ROOT / "out" / "sol" / "mir-analysis")))
    print(f"Replay output in {run}", flush=True)
    check_rattle(run)
    capture(run / "revision.txt", ["git", "rev-parse", "HEAD"])
    env = dict(os.environ, ANTT_CACHE_DIR=str(run / "cache"))
    _, surface = capture(run / "surface.log", [TOOLS / "antt", "check", "-j", "3", PROJECT / "src"], env)
    names = [f"MIRAnalysis.{module}.{claim}" for module, claims in CLAIMS.items() for claim in claims]
    kernel = replay_kernel(run, env, names)
    print(f"Both kernels checked {len(names)} named claims with empty axiom reports", flush=True)

    def nf(name):
        return capture(run / f"{name}.mir", [TOOLS / "antt", "nf", "--whole",
            PROJECT / "src" / "Examples.antt", name], env)[0]

    observations = decode(nf("direct-observations"))
    require(observations == [("some", str(n)) for n in (0, 4, 4, 5, 2, 3)],
            "Unexpected direct Rattle denotation result")
    print("Rattle's denotation returned the six expected words", flush=True)

    [body] = decode(nf("executable"))
    packets = [[int(v) for v in packet] for packet in decode(nf("packets"))]
    width = int(nf("words"))
    invoke, lines = build(run, "analyzer", body, width)
    require(len(packets) == len(FIXTURES), "Missing example packet")
    for (name, expected), packet in zip(FIXTURES.items(), packets, strict=True):
        require(len(packet) == 1 + 4 * CAPACITY, f"Bad fixture width for {name}")
        require(invoke(packet) == oracle(packet) == expected, f"Plan mismatch for {name}")
    overflow = [CAPACITY + 1, *packets[0][1:]]
    require(invoke(overflow) == oracle(overflow) == 5, "Over-budget fallback")
    randomizer = random.Random(37)
    comparisons = 4096
    for trial in range(comparisons):
        count = randomizer.randrange(CAPACITY + 2)
        rowcount = min(count, CAPACITY)
        packet = [count]
        for i in range(CAPACITY):
            if i < rowcount:
                packet.extend((randomizer.randrange(12), randomizer.randrange(i + 4),
                    randomizer.randrange(i + 4), randomizer.choice((0, 1, 2, 3, OFFSET_LIMIT - 1, OFFSET_LIMIT))))
            else:
                packet.extend((0, 0, 0, 0))
        require(invoke(packet) == oracle(packet), f"Random tape {trial} {packet}")
    print(f"Executed the same MIR against {len(FIXTURES) + 1} fixtures and {comparisons} generated tapes", flush=True)

    bad_invoke, _ = build(run, "arithmetic-mutant", body, width, mutate=True)
    rejected = [name for (name, expected), row in zip(FIXTURES.items(), packets, strict=True)
                if bad_invoke(row) != expected]
    require({"paths", "delannoy", "suffix"} <= set(rejected), "Arithmetic mutant escaped native execution")
    reject(run / "wrong-lowering", "Machine.antt", "(binary (add wrapping) word (lower-arg a) (lower-arg b))) tail",
           "(binary (RattleLanguage.Syntax.sub wrapping) word (lower-arg a) (lower-arg b))) tail", "stepped")
    reject(run / "wrong-join", "Codec.antt", "walk k (λ _. arms.next) (add arms (marker 6))",
           "walk k env (add arms (marker 6))", "dropped-at-join")
    reject(run / "wrong-budget", "Analysis.antt", "lt capacity used (o.lit 5)",
           "lt used capacity (o.lit 5)", "excess")
    reject(run / "wrong-call-event", "Codec.antt", "instruction self d a b env t = binary 5 d a b env t",
           "instruction self d a b env t = binary 4 d a b env t", "instruction-law")
    [corpus] = decode(nf("corpus-executable"))
    corpus_packets = [[int(v) for v in packet] for packet in decode(nf("corpus-packets"))]
    corpus_expected = [int(n) for n in decode(nf("corpus-legacy"))]
    corpus_width = int(nf("corpus-words"))
    corpus_invoke, _ = build(run, "corpus", corpus, corpus_width)
    require(len(corpus_packets) == len(corpus_expected) == 11, "Incomplete Mixie corpus")
    for number, (packet, expected) in enumerate(zip(corpus_packets, corpus_expected, strict=True)):
        require(corpus_invoke(packet) == oracle(packet) == expected, f"Corpus case {number}")
    print("All 11 installed-input tables matched Mixer.DP.analyze", flush=True)

    report = {"status": "passed", "surface_seconds": surface, "dual_kernel_seconds": kernel, "claims": len(names),
              "both_kernels_no_axioms": names,
              "register_words": width, "c_lines": lines, "fixtures": len(FIXTURES) + 1,
              "direct_denotation_cases": len(observations),
              "generated_tapes": comparisons, "corpus_tables": len(corpus_packets),
              "corpus_register_words": corpus_width, "native_mutation_detected_by": rejected,
              "rejected_mutations": ["wrong-lowering", "wrong-join", "wrong-budget", "wrong-call-event"]}
    (run / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Replay passed. Report in {run / 'report.json'}")


if __name__ == "__main__":
    (ROOT / "out" / "sol" / "mir-analysis").mkdir(parents=True, exist_ok=True)
    main()
