"""Build and validate every program, then time each native execution path."""
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile

from compile import FLAGS, HERE, OUT, build, project, publish, recheck, run
from frontend import need, parse


def object_code(dest, name, macro):
    src = HERE if name in ("benchmark", "reference") else dest
    obj = dest / (name + ".o")
    run(*FLAGS, macro, "-c", src / (name + ".c"), "-o", obj)
    return sum(int(line.split()[1]) for line in run("size", "-A", obj).splitlines()
               if line.startswith(".text"))


def harness(dest):
    macro = "-D" + dest.name.upper()
    sizes = {name: object_code(dest, name, macro)
             for name in ("compiled", "reference", "vm", "program", "benchmark")}
    run(*FLAGS, *(dest / (name + ".o") for name in sizes), "-o", dest / "bench")
    return sizes


def sample(dest):
    lines = run(dest / "bench").splitlines()
    runs = [list(map(float, s.split())) for s in lines[1:]]
    need(len(runs) == 7 and all(len(row) == 3 for row in runs), "incomplete timings")
    vm, native, ref = [statistics.median(ns) for ns in zip(*runs)]
    return dict(cases=int(lines[0]), samples_ns=runs, vm_ns=vm, native_ns=native,
                ref_ns=ref, speedup=vm/native, relative_to_c=native/ref)


def negative(env):
    for body in ["return z", "return -1", "return 18446744073709551616",
                 "if x == 0:\n        z = x\n    return z",
                 "break", "z = missing(x, y)\n    return z"]:
        try:
            parse("def main(x, y):\n    " + body)
        except ValueError:
            continue
        raise RuntimeError(f"accepted invalid body {body}")
    path = OUT / "factorial/src/Lib.antt"
    original = path.read_text()
    old = "(mul wrapping)"
    need(original.count(old) == 1, "mutation lost target")
    try:
        path.write_text(original.replace(old, "(add wrapping)"))
        p = subprocess.run(["antt", "check", path], capture_output=True, text=True, env=env)
        log = p.stdout + p.stderr
        need(p.returncode == 1 and "TypeMismatch" in log and "in `exact`" in log, log[:800])
    finally:
        path.write_text(original)
    print("Rejected six invalid sources and an addition substituted for multiplication.")


def replay(env):
    # Evaluate the upstream MIR trees, including their real memory operations.
    # This bounded test is independent of the C VM and the unbounded theorem.
    probes = {
        "factorial": (5, 0, [0], 120), "gcd": (21, 14, [0], 7),
        "fibonacci": (3, 0, [0], 2), "power": (3, 2, [0], 9),
        "sum": (2, 0, [3, 5], 8), "sort": (1, 0, [3], 3),
        "bytecode": (2, 5, [1, 3], 15), "boundary": (41, 65, [0, 0], 21),
    }
    for name, (x, y, mem, expect) in probes.items():
        dest = OUT / name
        with tempfile.TemporaryDirectory() as work:
            path = project(Path(work), "probe-" + name)
            lib = json.loads((Path(work) / "antt-project.json").read_text())["name"]
            shutil.copyfile(HERE / "Probe.antt", path.with_name("Probe.antt"))
            args = f"{x} {y} [ " + ", ".join(map(str, mem)) + " ]"
            path.write_text(f"""pub mod Probe
from {lib}.Probe use probe
from std.Option use Option, some
from Prim.Native.Nat use ℕ
""" + (dest / "src/Lib.antt").read_text() + f"""
abbrev pub answers : List (Option ℕ)
answers = [ probe input {args}, probe output {args} ]
""")
            answer = run("antt", "nf", "--whole", "--process-memory", "1800MiB", path, "answers", env=env).strip()
            need(answer == f"some {expect} ∷ some {expect} ∷ []", f"{name}: {answer}")
        for executable in ("candidate", "interpreted"):
            value = run(dest / executable, *map(str, [x, y, *mem]))
            need(int(value) == expect, f"{name} disagreed with MIR")
    print("Source and residual Rattle MIR, interpreter and x86 agreed on all eight probes.")


def main():
    report = {"compiler": run("gcc", "--version").splitlines()[0], "cases": {}}
    cases = report["cases"]
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        # Separate the cost of loading dependencies from specialization.
        run("antt", "check", HERE.parent / "src/Words.antt", env=env)
        for path in sorted((HERE / "examples").glob("*.word")):
            dest = OUT / path.stem
            info = build(path, dest, env)
            info["text_bytes"] = harness(dest)
            cases[path.stem] = info
            print(f"{path.stem}: specialized in {info['specialize_s']:.3f}s, "
                  f"certificate checked in {info['proof_s']:.3f}s", flush=True)
        boundary = OUT / "boundary"
        build(HERE / "boundary.word", boundary, env)
        report["recheck_s"] = recheck(cache, [OUT / name for name in cases] + [boundary])
        for x, y in ((41, 65), (2**64 - 1, 0), (0, 64), (2**64 - 2, 63)):
            want = ((x + 1) % 2**64) >> (y % 64)
            for executable in ("candidate", "interpreted"):
                result = run(boundary / executable, str(x), str(y))
                need(int(result) == want, f"wrong boundary result {result}")
        print("Both paths passed the multi-function memory and arithmetic boundary cases.")
        negative(env)
        replay(env)
    print("case        VM ns   native ns    C ns   VM/native   native/C  code bytes")
    for name, info in cases.items():
        dest = OUT / name
        info.update(sample(dest))
        print(f"{name:<11} {info['vm_ns']:7.1f} {info['native_ns']:9.1f} {info['ref_ns']:7.1f}"
              f" {info['speedup']:9.2f}x {info['relative_to_c']:9.2f}x"
              f" {info['text_bytes']['compiled']:8}")
    publish(boundary)
    for name in cases:
        publish(OUT / name)
    (OUT / "bench.json").write_text(json.dumps(report, indent=2) + "\n")
    print(sum(x["cases"] for x in cases.values()), "matched returns and complete memories")


if __name__ == "__main__":
    main()
