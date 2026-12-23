"""Elaborate the suffix rule from scratch and verify the exported claims."""

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time


PROJECT = Path(__file__).resolve().parent
WORKTREE = PROJECT.parents[2]
BIN = WORKTREE.parent / "rattle/antt/target/release"
OUT = WORKTREE / "out/sol/suffix-rule"
CLAIMS = {
    "Rule": ("pure", "solve", "Fits"),
    "Recursive": ("run", "checked"),
    "Rolling": ("checked",),
    "Verify": ("verify",),
    "Challenges": (
        "source-exact", "target-exact", "challenge", "nonadjacent", "stair-cost",
        "take-ends-of-pair", "segment-products", "pair-or-pay", "broken-bridge",
        "tilings-with-holes", "decode-digits", "bandwidth-blocks",
    ),
    "Novel": (
        "rule", "proposal", "output", "checked", "input", "outside-library",
        "installer-fallback", "sample", "sample-fits", "singleton-overflow",
        "score-overflow",
    ),
}
MUTATIONS = {
    "wrong-proposal",
    "memory-score",
    "clobber-live-result",
}
MUTANT = """\
use SolSuffixRule.Rule as R
use SolSuffixRule.Novel as N
from Mixer.DP use propose
from Mixer.DPScalar use Scratch
from Mixer.Words use word
from Mixer.Arena use index
from RattleLanguage.Syntax use seq, skip, assign, load, copy
from std.Bool use true
from std.Path use refl, ◌≡◌

pub wrong-proposal : propose (R.source N.spec N.rule) ≡ R.source N.spec N.rule
wrong-proposal = refl

pub memory-score : R.pure (seq (assign 13 (load (index 0 (copy 1)))) skip) ≡ true
memory-score = refl

pub clobber-live-result : Scratch 9 word
clobber-live-result = refl
"""


def surface(cache, env):
    command = [BIN / "antt", "check", (PROJECT / "src").relative_to(WORKTREE)]
    result = subprocess.run(command, cwd=WORKTREE, env=env, text=True, capture_output=True)
    output = result.stdout + result.stderr
    print(output, end="", flush=True)
    result.check_returncode()
    modules = sorted((PROJECT / "src").glob("*.antt"))
    for module in modules:
        match = re.search(
            rf"^{re.escape(str(module.relative_to(WORKTREE)))}: \d+ declaration\(s\) admitted, "
            r"0 rejected, 0 with holes$",
            output, re.MULTILINE,
        )
        if not match:
            raise SystemExit(f"Missing clean fresh elaboration for {module.name} in {cache}.")


def replay(cache, env):
    claims = {f"SolSuffixRule.{module}.{name}" for module, names in CLAIMS.items()
              for name in names}
    flags = [arg for name in sorted(claims) for arg in ("--show", name)]
    command = [BIN / "antt-core", "--kernel", "both", "--allow-native-ext",
               "nat,char,string", "-j", "3", *flags, cache]
    reports = {}
    with subprocess.Popen(command, cwd=WORKTREE, env=env, stdout=subprocess.PIPE, text=True) as process:
        previous = ""
        for line in process.stdout:
            # --show prints large transitive proof bodies. Keep the report
            # immediately after each requested declaration's description.
            if line.startswith("-- it rests on "):
                match = re.search(r'"([^"]+)"', previous)
                if match and match[1] in claims:
                    reports[match[1]] = line.removeprefix("-- ").rstrip()
            elif line.startswith(("kernel:", "checked:", "native extensions enabled:")):
                print(line.rstrip(), flush=True)
            previous = line
        if process.wait():
            raise SystemExit("Dual-kernel replay failed.")
    missing = claims - reports.keys()
    with_axioms = {name for name, line in reports.items() if not line.endswith("; axioms: none")}
    if missing or with_axioms:
        raise SystemExit(f"Missing dependency reports: {sorted(missing)}. "
                         f"Reports with axioms: {sorted(with_axioms)}.")
    for name in sorted(reports):
        print(f"{name} {reports[name]}")
    print(f"Both kernels checked {len(claims)} named declarations with zero axioms.", flush=True)


def reject_mutations(project, env):
    config = json.loads((PROJECT / "antt-project.json").read_text())
    config["name"] = "SolSuffixRuleMutation"
    config["mounts"] = {name: str((PROJECT / path).resolve())
                        for name, path in config["mounts"].items()}
    config["mounts"]["SolSuffixRule"] = str(PROJECT)
    mutant = project / "src/Lib.antt"
    mutant.parent.mkdir(parents=True)
    (project / "antt-project.json").write_text(json.dumps(config))
    mutant.write_text(MUTANT)
    result = subprocess.run([BIN / "antt", "check", mutant], cwd=WORKTREE, env=env,
                            capture_output=True, text=True)
    output = result.stderr + result.stdout
    rejected = set(re.findall(r"TypeMismatch: in `([^`]+)`", output))
    if (result.returncode != 1 or rejected != MUTATIONS
            or f", {len(MUTATIONS)} rejected, 0 with holes" not in output):
        raise SystemExit(f"Expected only the specified type mismatches.\n{output}")
    print(f"Rejected mutations at their declarations: {', '.join(sorted(rejected))}.", flush=True)


def main():
    start = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="check-", dir=OUT) as work:
        work = Path(work)
        cache = work / "cache"
        cache.mkdir()
        env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
        surface(cache, env)
        elaborated = time.perf_counter()
        replay(cache, env)
        checked = time.perf_counter()
        reject_mutations(work / "mutation", env)
        done = time.perf_counter()
    print(f"Wall time {done - start:.2f}s (fresh elaboration {elaborated - start:.2f}s, "
          f"dual-kernel replay {checked - elaborated:.2f}s, mutations {done - checked:.2f}s).")


if __name__ == "__main__":
    main()
