"""Check the extracted graphs and site proofs, then check real proof objects with both binaries."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from direct.build import WORK, build
from direct.graph import graph, read_policy, table
from direct.pack import pack
from direct.validate import evidence, require
from test_arena import project
from test_dependent import cases

STOCK = WORK / "stock"
PUBLISHED = WORK / "antt-core"
RESULT = PUBLISHED
OPTIONS = ["--allow-native-ext", "nat,char,string"]


def run(cmd, **kwargs):
    p = subprocess.run(cmd, text=True, capture_output=True, **kwargs)
    return p.returncode, p.stdout + p.stderr


def verify_changes():
    generated = evidence()
    (WORK / "DirectSites.antt").write_text(generated)
    require(generated == Path("src/DirectSites.antt").read_text(), "stale proof obligations")
    mir = (WORK / "kernel.mir").read_text()
    mutations = [
        ("advance", "goto -> bb16;", "goto -> bb17;", "b15"),
        ("apply", "eval::mixie1_advance(", "eval::mixie0_advance(", "b6"),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        path = project(Path(tmp))
        for caller, old, bad, block in mutations:
            start = mir.index(f"fn eval::mixie1_{caller}(")
            end = mir.index("\n}", start)
            require(mir[start:end].count(old) == 1, "mutation lost its target")
            altered = mir[:start] + mir[start:end].replace(old, bad) + mir[end:]
            path.write_text(evidence(altered))
            code, log = run(["antt", "check", path])
            require(code == 1 and "TypeMismatch" in log and
                    f"site-eval-mixie1-{caller}-{block}" in log, log[:1200])
    print("AnTT refused a reversed MIR branch and an incorrect recursive mode.")
    # Changes outside the projection must be caught before evidence generation.
    call = "eval::mixie1_advance(copy _1,"
    require(mir.count(call) == 1, "mutation lost its call")
    try:
        evidence(mir.replace(call, "eval::mixie1_advance(move _1,"))
    except ValueError as exc:
        require("changed call operands" in str(exc), str(exc))
    else:
        raise RuntimeError("failed to detect a changed non-mode operand")
    print("The listing comparison caught a changed argument outside the projection.")


def verify_graph():
    text, counts = graph()
    (WORK / "KernelGraph.antt").write_text(text)
    require(text == Path("src/KernelGraph.antt").read_text(), "stale graph proof")
    print(f"Matched {counts['blocks']} source blocks including {counts['call']} internal calls.")
    # Exercise the graph proof independently of the earlier site checker.
    # Do not execute a modified checker.
    mir = (WORK / "kernel.mir").read_text()
    edits = [
        ("advice::eval::mixie1_accumulator", "3: bool) = const true;", "3: bool) = const false;"),
        ("eval::mixie1_force", "return: bb2, unwind: bb11", "return: bb3, unwind: bb11"),
        ("eval::mixie1_force", "return: bb2, unwind: bb11", "return: bb2, unwind: bb9"),
        ("eval::mixie1_chase", "eval::mixie1_normal(", "eval::mixie0_normal("),
        ("eval::mixie1_advance", "goto -> bb16;", "goto -> bb17;"),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        path = project(Path(tmp))
        for caller, old, bad in edits:
            start = mir.index(f"fn {caller}(")
            end = mir.index("\n}", start)
            require(mir[start:end].count(old) == 1, f"ambiguous edit in {caller}")
            altered = mir[:start] + mir[start:end].replace(old, bad) + mir[end:]
            if caller == "eval::mixie1_force":
                try:
                    table((WORK / "before.mir").read_text(), altered, read_policy(), WORK / "typed")
                except ValueError as exc:
                    require("typed MIR disagreement" in str(exc), str(exc))
                else:
                    raise RuntimeError("typed projection failed to detect a changed continuation")
            mutated, _ = graph(altered)
            path.write_text(mutated)
            code, log = run(["antt", "check", "--process-memory", "1800MiB", path])
            require(code == 1 and "TypeMismatch" in log and "in `exact`" in log,
                    f"failed to reject change in {caller}: {log[:800]}")
    print("Graph equality rejected a store, return, cleanup, recursive edge and jump mutation.")


def verify_typed():
    text, counts = pack()
    (WORK / "KernelTyped.antt").write_text(text)
    require(text == Path("src/KernelTyped.antt").read_text(), "stale typed MIR proof")
    print(f"Matched {counts['bodies']} typed bodies, {counts['blocks']} blocks, "
          f"{counts['calls']} internal calls and {counts['types']} type IDs.")
    with tempfile.TemporaryDirectory() as tmp:
        path = project(Path(tmp))
        raw = shutil.copytree(WORK / "raw", Path(tmp) / "raw")
        normal = "output.eval.mixie1_normal"
        term = (raw / normal).read_text().split()[1]
        chase = [(raw / f"output.eval.mixie{bit}_chase").read_text().split()[0]
                 for bit in (0, 1)]
        # Work upstream of packing. Each edit must fail the intended
        # obligation, even with no help from the Rust or listing audits.
        edits = [
            ("input.eval.advance", "switchInt (copy 4 0)", "switchInt (move 4 0)", "source-valid"),
            (normal, "[0, 1, 6,", "[0, 1, 4, 6,", "output-valid"),
            (normal, "(move 4 0)", f"(move 4 {term})", "output-valid"),
            ("output.eval.mixie1_force", f"(invoke {chase[1]} ", f"(invoke {chase[0]} ", "specialized"),
            ("output.eval.mixie1_advance", "(copy 4 0), (copy 5 0)", "(copy 5 0), (copy 5 0)",
             "specialized"),
            (normal, f"(copy 3 {term})", f"(copy 5 {term})", "operands"),
        ]
        for name, old, bad, obligation in edits:
            dump = raw / name
            original = dump.read_text()
            require(original.count(old) == 1, f"ambiguous typed edit in {name}")
            dump.write_text(original.replace(old, bad))
            mutated, _ = pack(raw)
            dump.write_text(original)
            path.write_text(mutated)
            code, log = run(["antt", "check", "--process-memory", "2400MiB", path])
            require(code == 1 and "TypeMismatch" in log and f"in `{obligation}`" in log,
                    f"failed to reject {old} in {name} at {obligation}: {log[:1100]}")
    print("AnTT refused a moved test, mode access, wrong type, callee and two argument swaps.")


def judgments():
    results = [0, 0]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "Choice.core.antt"
        for ((ty, _), (body, _)), good, _ in cases():
            path.write_text(f"choose : {ty}\nchoose = {body}\n")
            for binary in (STOCK, RESULT):
                code, log = run([binary, "--kernel", "proved", path])
                if good:
                    require(code == 0 and "checked: 1 item" in log and "passed" in log, log[:800])
                else:
                    require(code == 1 and "TypeMismatch" in log and "choose" in log, log[:800])
            results[int(good)] += 1
    print(f"Both binaries accepted {results[1]} and rejected {results[0]} core judgments.")


def observe(cache):
    # Real native execution. These are one-shot breakpoints, so they do
    # not impose a debugger stop on every subsequent evaluator entry.
    script = WORK / "reach.gdb"
    commands = ["set pagination off", "set confirm off", "set debuginfod enabled off",
                "set disable-randomization off"]
    for bit in (0, 1):
        commands += [f"tbreak 'antt_proved_kernel::eval::mixie{bit}_normal'", "commands",
                     "silent", f"echo reached-mode-{bit}\\n", "continue", "end"]
    script.write_text("\n".join(commands + ["run"]) + "\n")
    code, log = run(["gdb", "-nx", "-q", "--batch", "-x", script, "--args", RESULT,
                     "--kernel", "proved", *OPTIONS, "-j", "1", cache])
    (WORK / "reach.log").write_text(log)
    require(code == 0 and "passed" in log and "exited normally" in log and
            all(f"reached-mode-{i}" in log for i in (0, 1)), log[:1000])
    print("GDB observed both specialized normalizers during proof checking.")


def recheck(probe):
    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp).resolve()
        code, log = run(["antt", "check", "src"], env=dict(os.environ, ANTT_CACHE_DIR=str(cache)))
        require(code == 0, log[-1200:])
        counts = []
        for binary, kernel in [(STOCK, "both"), (RESULT, "proved")]:
            code, log = run([binary, "--kernel", kernel, *OPTIONS, "-j", "3", cache])
            (WORK / f"{binary.name}.log").write_text(log)
            checked = re.search(r"^checked: ([1-9]\d*) items", log, re.M)
            require(code == 0 and "passed" in log and checked, log[:1000])
            counts.append(int(checked[1]))
        require(counts[0] == counts[1], "recheck covered different item counts")
        print(f"Both stock kernels and the specialized proved kernel checked {counts[0]} items.")
        if probe:
            observe(cache)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", action="store_true", help="use a previous direct build")
    parser.add_argument("--probe", action="store_true", help="observe both modes with GDB")
    options = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    if not options.reuse:
        build()
        RESULT = WORK / "candidate"
    verify_changes()
    verify_graph()
    verify_typed()
    judgments()
    recheck(options.probe)
    if not options.reuse:
        RESULT.replace(PUBLISHED)
        print(f"Installed the checked candidate at {PUBLISHED}")
