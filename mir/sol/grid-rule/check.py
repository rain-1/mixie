"""Check the row schedules from a fresh AnTT cache with both kernels."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time


PROJECT = Path(__file__).resolve().parent
ROOT = PROJECT.parents[2]
TOOLS = ROOT.parent / "rattle/antt/target/release"
CLAIMS = {
    "Schedule.law", "Schedule.legacy-count", "Schedule.legacy-table",
    "Schedule.legacy-sweep", "Row.run", "Row.from-legacy", "Row.legacy-run",
    "Run.checked", "Source.checked",
    "Install.refuse", "Install.fallback", "Install.selected", "Install.installed", "Install.complete",
    "Examples.legacy-verified", "Examples.paths", "Examples.delannoy",
    "Examples.restart-word", "Examples.restart-count", "Examples.restart-installed",
    "Checks.paths-accepted", "Checks.delannoy-accepted",
    "Checks.paths-installed", "Checks.delannoy-installed", "Checks.restart-at-bounds",
    "Checks.restart-at-zero-width", "Checks.restart-installed", "Checks.restart-sample",
    "Checks.width-refused", "Checks.arithmetic-refused", "Checks.multiply-refused",
    "Checks.strict-add-refused", "Checks.source-refused",
}
MUTATIONS = {
    "accept-wide": "restart-accepted (add wrapping) 1 41 ≡ true",
    "accept-large": "restart-accepted (add wrapping) 24 40 ≡ true",
    "accept-multiply": "restart-accepted (mul wrapping) 2 2 ≡ true",
    "accept-strict": "restart-accepted (add strict) 2 2 ≡ true",
    "accept-wrong-source": (
        "I.accepted E.restart E.restart-grid T.paths (add wrapping) 2 2 T.paths-input ≡ true"
    ),
}


def replay(cache, env):
    names = {f"SolGridRule.{claim}" for claim in CLAIMS}
    shows = [arg for name in sorted(names) for arg in ("--show", name)]
    command = [TOOLS / "antt-core", "--kernel", "both", "--allow-native-ext",
               "nat,char,string", "-j", "3", *shows, cache]
    reports = {}
    with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, text=True) as process:
        previous = ""
        for line in process.stdout:
            if line.startswith(("kernel:", "checked:", "passed")):
                print(line.rstrip(), flush=True)
            if line.startswith("-- it rests on "):
                match = re.search(r'"([^"]+)"', previous)
                if match:
                    reports[match[1]] = line.rstrip()
            previous = line
        if process.wait():
            raise SystemExit("Dual-kernel replay failed.")
    missing = names - reports.keys()
    with_axioms = {name for name, report in reports.items() if not report.endswith("; axioms: none")}
    if missing or with_axioms:
        raise SystemExit(f"Missing dependency reports: {sorted(missing)}. "
                         f"Reports with axioms: {sorted(with_axioms)}.")
    for name in sorted(names):
        print(name, reports[name])


def reject_mutations(negative, env):
    shutil.copytree(PROJECT / "src", negative / "src")
    config = json.loads((PROJECT / "antt-project.json").read_text())
    config["mounts"] = {name: str((PROJECT / path).resolve())
                        for name, path in config["mounts"].items()}
    (negative / "antt-project.json").write_text(json.dumps(config))
    checks = negative / "src/Checks.antt"
    with checks.open("a") as source:
        for name, claim in MUTATIONS.items():
            source.write(f"\npub {name} : {claim}\n{name} = refl\n")
    result = subprocess.run([TOOLS / "antt", "check", "-j", "3", checks], env=env,
                            capture_output=True, text=True)
    output = result.stdout + result.stderr
    rejected = set(re.findall(r"TypeMismatch: in `([^`]+)`", output))
    if (result.returncode != 1 or rejected != MUTATIONS.keys()
            or f", {len(MUTATIONS)} rejected, 0 with holes" not in output):
        raise SystemExit(f"Expected only the five false acceptance claims to fail.\n{output}")
    print("Rejected false acceptance claims:", ", ".join(sorted(rejected)), flush=True)


def main():
    (ROOT / "out").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="grid-rule-", dir=ROOT / "out") as tmp:
        work = Path(tmp)
        cache = work / "cache"
        cache.mkdir()
        env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
        start = time.perf_counter()
        subprocess.run([TOOLS / "antt", "check", "-j", "3", PROJECT / "src"], env=env, check=True)
        surface = time.perf_counter()
        replay(cache, env)
        kernels = time.perf_counter()
        reject_mutations(work / "negative", env)
        end = time.perf_counter()
    print(f"Wall time {end - start:.2f}s (fresh check {surface - start:.2f}s, "
          f"dual-kernel replay {kernels - surface:.2f}s, mutations {end - kernels:.2f}s).")


if __name__ == "__main__":
    main()
