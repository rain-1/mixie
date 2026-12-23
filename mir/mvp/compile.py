"""Specialize the Words interpreter, check the exact MIR, then build x86-64."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import time

import backend
import image
from frontend import encode, need, parse

HERE = Path(__file__).resolve().parent
MIR = HERE.parent
OUT = MIR.parent / "out/mvp"
FLAGS = ["gcc", "-O3", "-std=c11", "-march=x86-64", "-fno-lto", "-I", str(HERE)]
HEADER = """use Mixer.StageProgram as Pipeline
from Mixer.Words use Same, branch, dispatch-free, end, imm, leave, make, op, while
from std.Bool use true
from Mixer.Program use version
from Mixer.Effects use blank
from RattleLanguage.Syntax use
    Body, Function, add, assign, binary, bit_and, bit_xor, block, call, cond, constant,
    copy, deref, eq, exit, function, further, int, le, load, loop, lt, mul, ne, operand,
    rem, return, seq, shr, skip, store, strict, sub, u64, wrapping
from std.List use List, [], map, ◌∷◌
from std.Path use refl, sym, ◌∙◌, ◌≡◌

"""


def run(*cmd, **kwargs):
    p = subprocess.run(cmd, text=True, capture_output=True, **kwargs)
    if p.returncode:
        raise RuntimeError(f"{cmd[0]} failed\n{(p.stderr + p.stdout)[:2000]}")
    return p.stdout


def project(work, text):
    config = json.loads((MIR / "antt-project.json").read_text())
    config["name"] = "Example" + hashlib.sha256(text.encode()).hexdigest()[:16]
    config["mounts"] = {k: str((MIR / v).resolve()) for k, v in config["mounts"].items()}
    config["mounts"]["Mixer"] = str(MIR)
    (work / "antt-project.json").write_text(json.dumps(config, indent=2))
    (work / "src").mkdir(exist_ok=True)
    return work / "src/Lib.antt"


def function_table(program, trees):
    bodies = ",\n  ".join(f"make {n} {backend.term(tree)}"
                          for (n, _), tree in zip(program, trees, strict=True))
    return f"""
abbrev pub output : List Function
output = [\n  {bodies}\n]

"""


def certificate(program, trees):
    return function_table(program, trees) + """pub supported : Pipeline.accepts program ≡ true
supported = refl

pub exact : Pipeline.compiled program ≡ output
exact = refl

pub direct : map (version blank) input ≡ output
direct = sym (Pipeline.agreement program supported) ∙ exact

pub eliminated : dispatch-free output ≡ true
eliminated = refl

pub correct : Same input output
correct = Pipeline.checked program output supported exact
"""


def build(path, dest, env, compiler=None):
    need(platform.machine() == "x86_64", "the native backend targets x86-64 Linux")
    text = path.read_text()
    program = parse(text)
    dest.mkdir(parents=True, exist_ok=True)
    frozen = image.load(compiler) if compiler else ""
    expr = "map (λ f. f.body) (Pipeline.load stored program)" if compiler else "Pipeline.bodies program"
    module = project(dest, text + frozen)
    inputs = ",\n  ".join(f"({n}, {encode(body)})" for n, body in program)
    source = HEADER + frozen + f"""abbrev program : Pipeline.Module
program = [\n  {inputs}\n]

abbrev input : List Function
input = Pipeline.original program

abbrev pub bodies : List Body
bodies = {expr}
"""
    module.write_text(source)
    t0 = time.perf_counter()
    printed = run("antt", "nf", "--whole", module, "bodies", env=env)
    trees = backend.decode(printed)
    native = backend.native(trees, program)
    t1 = time.perf_counter()
    # Serialize the parsed trees back into the proof. A parser error that
    # changes a local, literal, call, etc. must fail at exact.
    module.write_text(source + certificate(program, trees))
    run("antt", "check", module.parent, env=env)
    t2 = time.perf_counter()
    (dest / "residual.mir").write_text(printed)
    (dest / "compiled.c").write_text(native)
    (dest / "program.c").write_text(backend.bytecode(program))
    handlers = run("antt", "nf", "--whole", MIR / "src/Words.antt", "sample", env=env)
    (dest / "vm.c").write_text(backend.vm(backend.decode(handlers)))
    run(*FLAGS, "-DVM", HERE / "run.c", dest / "program.c", dest / "vm.c",
        "-o", dest / "interpreted")
    start = time.perf_counter()
    run(*FLAGS, "-S", dest / "compiled.c", "-o", dest / "compiled.s")
    run(*FLAGS, HERE / "run.c", dest / "compiled.s", "-o", dest / "candidate")
    native_time = time.perf_counter() - start
    return dict(specialize_s=t1-t0, proof_s=t2-t1, native_s=native_time,
                mir_bytes=len(printed.encode()), functions=len(program))


def recheck(cache, destinations, extra=(), include=(), step_limit=None, *, axiom_free=False):
    # Checking a single AnTT file may cache only imports. Check the project
    # directory above and require that each emitted theorem can be found.
    names = [json.loads((d / "antt-project.json").read_text())["name"] for d in destinations]
    show = [arg for name in names for thm in ("correct", "eliminated", "direct", "exact", *extra)
            for arg in ("--show", f"{name}.{thm}")]
    show.extend(arg for item in include for arg in ("--show", item))
    limits = ["--step-limit", str(step_limit)] if step_limit else []
    start = time.perf_counter()
    p = subprocess.run(["antt-core", *limits, "--kernel", "both", "--allow-native-ext",
                        "nat,char,string", "-j", "3", *show, cache], text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    count = re.search(r"^checked: ([1-9]\d*) items", p.stdout, re.M)
    need(p.returncode == 0 and "passed" in p.stdout and count, p.stdout[-1400:])
    if axiom_free:
        reports = [line for line in p.stdout.splitlines() if line.startswith("-- it rests on ")]
        need(len(reports) == len(show) // 2 and
             all(line.endswith("; axioms: none") for line in reports),
             "missing proof dependency report or unexpected axiom")
        print(f"Checked {len(reports)} named conclusions without axioms.")
    noun = "certificate" if len(names) == 1 else "certificates"
    suffix = f" including {len(names)} generated {noun}" if names else ""
    print(f"Both kernels checked {count[1]} items{suffix}.")
    return time.perf_counter() - start


def publish(dest):
    (dest / "candidate").replace(dest / "compiled")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--compiler", type=Path, help="recheck and run a saved Words compiler")
    args = parser.parse_args()
    need(re.fullmatch(r"[a-zA-Z0-9_-]+", args.source.stem), "use a simple source name")
    dest = OUT / args.source.stem
    with tempfile.TemporaryDirectory() as cache:
        result = build(args.source, dest, dict(os.environ, ANTT_CACHE_DIR=cache), args.compiler)
        result["recheck_s"] = recheck(cache, [dest], extra=("works",) if args.compiler else ())
        publish(dest)
    print(json.dumps(result, indent=2))
    print(dest / "compiled")


if __name__ == "__main__":
    main()
