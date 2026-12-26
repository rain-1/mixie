"""Measure the residual Producer7 evaluator in a joint cold verification."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
sys.path.insert(0, str(BASE / "modular"))
from replication.run import CLAIMS, IMPORTS, PROJECT, definitions, setup

FROG = BASE.parent / "frog-spec"
FROG_CLAIMS = tuple(
    f"FrogSpec.{module}.{claim}"
    for module, names in (
        ("Energy", "scheme-gap witness lower-bound optimal"),
        ("Checks", "sample-energy sample-cost tied-routes wrong-sample wrong-recurrence-refuted"),
    )
    for claim in names.split()
)
PRODUCER_CLAIMS = tuple(f"{PROJECT}.{name}" for name in CLAIMS)
LAW = f"{PROJECT}.residual-eval-law"
ARMS = ("stock-a", "stock-b", "residual")
ALIAS = "    eval = execute arena rd len wr cap args"
LAW_HEAD = """
    pub residual-eval-law : (op : Op) (k : Machine) (pc : ℕ) (r : Memory)
        (n : ℕ) (buf : Pending) →
        eval op k pc r n buf ≡ execute arena rd len wr cap args op k pc r n buf
"""


def residualize(simulation, direct):
    start = direct.index("    execute (constant")
    end = direct.index("\n\n    abbrev run", start)
    clauses = direct[start:end].replace("    execute ", "    eval ")
    cases = re.findall(r"^    eval (.+?) k pc r n buf =", clauses, re.M)
    if len(cases) != 10 or simulation.count(ALIAS) != 1:
        raise ValueError("unexpected evaluator source")
    law = "".join(f"    residual-eval-law {case} k pc r n buf = refl\n" for case in cases)
    return simulation.replace(ALIAS, clauses + "\n" + LAW_HEAD + law, 1)


def command(work, label, env, *args):
    result = subprocess.run(args, env=env, text=True, capture_output=True)
    (work / f"{label}.log").write_text(result.stdout)
    (work / f"{label}.err").write_text(result.stderr)
    if result.returncode:
        raise RuntimeError(f"{label} exited {result.returncode} in {work}\n"
                           f"{result.stderr[-5000:]}\n{result.stdout[-3000:]}")
    return result.stdout


def arm(work, candidate):
    work.mkdir()
    original = (BASE / "producer7/Simulation.antt").read_text()
    parts = definitions()
    text = residualize(original, (BASE / "checked5/Direct.antt").read_text()) if candidate else original
    source, cache, env = setup(work, parts + [text])
    source.write_text(IMPORTS + source.read_text())
    command(work, "producer", env, "antt", "check", "-j", "1", str(source.parent))
    command(work, "frog", env, "antt", "check", "-j", "1", str(FROG / "src"))
    names = PRODUCER_CLAIMS + FROG_CLAIMS + ((LAW,) if candidate else ())
    flags = [value for name in names for value in ("--show", name)]
    output = command(work, "audit", env, "antt-core", "--allow-native-ext", "char,nat,string", "--kernel", "both", "-j", "1", *flags, str(cache))
    lines = output.splitlines()
    audits = [line for line in lines if line.startswith("-- it rests on ")]
    if not output.rstrip().endswith("passed") or len(audits) != len(names):
        raise ValueError("incomplete audit")
    if any(not line.endswith("; axioms: none") for line in audits):
        raise ValueError("unexpected axioms")
    statements = {}
    for name in names:
        matches = {line for line in lines if line.startswith(f'"{name}" : ')}
        if len(matches) != 1:
            raise ValueError(f"missing or ambiguous {name}")
        statements[name] = matches.pop()
    print(json.dumps(dict(statements=statements, modules=len(list(cache.glob("*.oantt"))),
                          items=re.findall(r"^checked: (\d+) items$", output, re.M)),
                     ensure_ascii=False))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(work):
    if os.sched_getaffinity(0) != {3}:
        raise ValueError("use taskset -c 3")
    work.mkdir()
    reference = None
    samples = []
    print(json.dumps(dict(binaries={name: digest(Path(shutil.which(name)))
                                    for name in ("antt", "antt-core")},
                          protocol=digest(HERE / "PROTOCOL.md"))), flush=True)
    for index in range(3):
        order = ARMS[index:] + ARMS[:index]
        row = dict(round=index, order=order)
        for name in order:
            sample = work / f"{index}-{name}"
            metrics = sample.with_suffix(".time")
            result = subprocess.run(
                ["/usr/bin/time", "-o", str(metrics), "-f", "%e %U %S %M",
                 sys.executable, "-B", __file__, str(sample), name],
                capture_output=True, text=True,
            )
            if result.returncode:
                raise RuntimeError(result.stderr)
            observation = json.loads(result.stdout)
            signature = observation.pop("statements")
            signature.pop(LAW, None)
            if reference is None:
                reference = signature
            if signature != reference:
                raise ValueError("changed public statements")
            wall, user, system, rss = metrics.read_text().split()
            observation.update(wall_s=float(wall), cpu_s=float(user)+float(system), rss_kib=int(rss))
            row[name] = observation
            print(json.dumps(dict(round=index, arm=name, **observation)), flush=True)
        samples.append(row)
    for metric in ("wall_s", "cpu_s"):
        gains, gaps = [], []
        for row in samples:
            a, b, residual = (row[arm][metric] for arm in ARMS)
            baseline = (a + b) / 2
            gains.append((baseline - residual) / baseline)
            gaps.append(abs(a - b) / baseline)
        print(json.dumps(dict(metric=metric, median_gain=statistics.median(gains),
                              gains=gains, stock_gaps=gaps)), flush=True)
    (work / "statements.json").write_text(json.dumps(reference, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    path = Path(sys.argv[1]).resolve()
    if len(sys.argv) == 3:
        arm(path, sys.argv[2] == "residual")
    else:
        run(path)
