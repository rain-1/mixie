"""Reproduce the Mixie edit and verification baseline without touching the working tree."""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import ten
from compile import MIR

RATTLE = MIR.parent.parent / "rattle"
OUT = MIR.parent / "out" / "audit"


def timed(results, label, action):
    start = perf_counter()
    result = action()
    seconds = round(perf_counter() - start, 3)
    results[label] = seconds
    print(f"{label:34} {seconds:8.3f} s", flush=True)
    return result


def pipeline(work):
    """Observe the ordinary ten-dp driver, including its private, fresh caches."""
    run = subprocess.run
    times = {}

    def observe(cmd, **kwargs):
        exe = Path(cmd[0]).name
        if exe not in ("antt", "antt-core"):
            return run(cmd, **kwargs)
        if exe == "antt-core":
            label = "both kernels and claims"
        elif cmd[1] == "nf":
            label = "normalize " + cmd[-1]
        elif Path(cmd[-1]) == dest / "src":
            label = "check export" if "check draft" in times else "check draft"
        else:
            label = "reject output" if "reject input" in times else "reject input"
        if label in times:
            raise RuntimeError(f"unrecognized repeated step {label}, update the audit labels")
        return timed(times, label, lambda: run(cmd, **kwargs))

    dest = work / "driver"
    with patch.object(subprocess, "run", observe):
        programs, originals, _ = ten.check_tables(dict(os.environ, ANTT_CACHE_DIR=str(work / "final")), dest, True)
    timed(times, "native and differential tests", lambda: ten.compare(programs, originals, dest, True))
    return times


# Two witnesses for existing universal contracts. Keep inputs small so that
# elaboration measures the dependency graph rather than exponential evaluation.
EXAMPLES = """
pub audit-houses : Example I.nonadjacent [ 2, 7, 9, 3, 1 ] 12
audit-houses = example houses [ 2, 7, 9, 3, 1 ] refl

pub audit-paths : (m : Arena) → O.Checked I.paths 5 m 0 2 3 (post m 10)
audit-paths m = O.check (child {m = m} {i = 2} {n = 3}
    (G.run m false 5 2 3 omega omega omega (B.grid false 2 3 omega)))
"""


def edits(work):
    root = work / "project"
    shutil.copytree(MIR / "src", root / "src")
    config = json.loads((MIR / "antt-project.json").read_text())
    config["mounts"] = {k: str((MIR / v).resolve()) for k, v in config["mounts"].items()}
    (root / "antt-project.json").write_text(json.dumps(config))
    cache = work / "cache"
    env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
    times = {}

    def check(label, *cmd, reject=None, reason=""):
        def execute():
            r = subprocess.run(cmd, env=env, cwd=root, text=True, capture_output=True)
            log = r.stdout + r.stderr
            if reject is not None:
                if r.returncode != 1 or reject not in log or reason not in log:
                    raise RuntimeError(log[-2000:])
            elif r.returncode:
                raise RuntimeError(log[-2000:])
            return log

        log = timed(times, label, execute)
        (OUT / (label + ".log")).write_text(log)

    check("cold", "antt", "check", "src")
    check("warm", "antt", "check", "src")
    examples = root / "src/TenExamples.antt"
    examples.write_text(examples.read_text() + EXAMPLES)
    check("add-examples", "antt", "check", "src")
    check("focused", "antt", "check", "src/TenExamples.antt")
    # Prove sensitivity to an edit in a dependency even after priming the cache.
    dep = root / "src/TenMIR.antt"
    original = dep.read_text()
    old = "score houses = calc 13 (add wrapping) (copy 5) (copy 12)"
    if original.count(old) != 1:
        raise ValueError("update the audit mutation for the current TenMIR")
    dep.write_text(original.replace(old, old.replace("copy 12", "copy 9")))
    check("invalid-dependency", "antt", "check", "src/TenExamples.antt", reject="TypeMismatch: in `combine-code`")
    # Move the write AND its consumer. Local 5 is a word in both frames,
    # but must survive the assignment even though this score never rereads it.
    score = old + " (greatest (copy 9) (copy 13))"
    if original.count(score) != 1:
        raise ValueError("update the scratch relocation for the current TenMIR")
    for label, slot, reason in (
        ("free", 14, ""),
        ("live", 5, "`true` ≟ `false`"),
        ("boolean", 3, "`some bool` (left)"),
        ("target-only", 16, "`none` (left)"),
    ):
        dep.write_text(original.replace(score, score.replace("13", str(slot))))
        check("scratch-" + label, "antt", "check", "src/TenScore.antt",
              reject="TypeMismatch: in `combine-code`" if reason else None, reason=reason)
    dep.write_text(original)
    check("restored", "antt", "check", "src")
    # Independently check the edited project in a fresh cache, excluding the failed probe.
    cache = work / "replay"
    env["ANTT_CACHE_DIR"] = str(cache)
    check("edited-cold", "antt", "check", "src")
    names = ("Mixer.TenExamples.audit-houses", "Mixer.TenExamples.audit-paths",
             "Mixer.DPScalar.plus", "Mixer.DPScalar.times", "Mixer.DPScalar.minus",
             "Mixer.TenScore.combine-code")
    check("replay", "antt-core", "--kernel", "both", "--allow-native-ext", "nat,char,string",
          "-j", "3", *[arg for name in names for arg in ("--show", name)], cache)
    roots = [s for s in (OUT / "replay.log").read_text().splitlines() if s.startswith("-- it rests on ")]
    if len(roots) != len(names) or not all(s.endswith("; axioms: none") for s in roots):
        raise RuntimeError("expected all example and arithmetic conclusions with no axioms")
    return times


def development(work):
    """Run the actual fast command across successive edits in a disposable checkout."""
    root = work / "mixie/mir"
    root.mkdir(parents=True)
    (work / "rattle").symlink_to(RATTLE, target_is_directory=True)
    for subdir in ("mvp", "src"):
        shutil.copytree(MIR / subdir, root / subdir)
    shutil.copy(MIR / "antt-project.json", root)
    (root / "ten").mkdir()
    for path in (MIR / "ten").glob("*.mir"):
        shutil.copy(path, root / "ten")
    times = {}

    def run(label, reject=None, selected=None):
        args = ["--case", selected] if selected else []
        result = timed(times, label, lambda: subprocess.run(
            [sys.executable, "-B", "mvp/ten.py", "--check", *args], cwd=root,
            capture_output=True, text=True))
        log = result.stdout + result.stderr
        (OUT / (label + ".log")).write_text(log)
        if reject is None:
            result.check_returncode()
        elif not result.returncode or reject not in log:
            raise RuntimeError(f"expected rejection of {reject}\n{log[-1000:]}")

    run("dev-cold")
    run("dev-warm")
    examples = root / "src/TenExamples.antt"
    original = examples.read_text()
    answer = ten.CASES["paths"].answer
    examples.write_text(original.replace(f"post m {answer}", f"post m {answer + 1}"))
    run("dev-stale-fixture", "stale TenExamples fixtures")
    regenerate = [sys.executable, "-B", "mvp/ten.py", "--write-examples"]
    subprocess.run(regenerate, cwd=root, check=True)
    if examples.read_text() != original:
        raise RuntimeError("shared example regeneration changed the original proofs")
    # Even matching generated text cannot make a false manifest answer true.
    manifest = root / "mvp/ten_cases.py"
    definitions = manifest.read_text()
    if definitions.count(str(answer)) != 1:
        raise ValueError("update the Paths answer mutation for the current manifest")
    manifest.write_text(definitions.replace(str(answer), str(answer + 1)))
    subprocess.run(regenerate, cwd=root, check=True)
    run("dev-false-fixture", "TypeMismatch: in `paths`", selected="paths")
    manifest.write_text(definitions)
    subprocess.run(regenerate, cwd=root, check=True)
    edited = examples.read_text() + EXAMPLES
    examples.write_text(edited)
    run("dev-edit")
    examples.write_text(edited.replace("3, 1 ] 12", "3, 1 ] 13"))
    run("dev-wrong-answer", "TypeMismatch: in `audit-houses`")
    examples.write_text(edited)
    table = root / "ten/decode-digits.mir"
    good = table.read_text()
    table.write_text(good.replace("(constant (int u64) 26)", "(constant (int u64) 27)"))
    run("dev-paths-only", selected="paths")
    run("dev-digits-only", "TypeMismatch: in `source-decode-digits`", selected="decode-digits")
    run("dev-bad-table", "TypeMismatch: in `source-decode-digits`")
    table.write_text(good)
    run("dev-recovered")
    return times


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = (edits, pipeline, development)
    parser.add_argument("--only", choices=[task.__name__ for task in tasks])
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    def revision(path):
        return subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"], text=True).strip()

    for task in tasks:
        if args.only and args.only != task.__name__:
            continue
        report = dict(mixie=revision(MIR), rattle=revision(RATTLE), python=platform.python_version(),
                      platform=platform.platform())
        with tempfile.TemporaryDirectory() as work:
            report["phases"] = timed(report, "total", lambda: task(Path(work)))
        (OUT / (task.__name__ + ".json")).write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
