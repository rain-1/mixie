"""Check the compositional theorems and replay negative cases in both kernels."""

import os
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
PROJECT = "SolBootstrapComposition"
CLAIMS = (
    "second-compilation", "third-generation", "second-projection",
    "third-projection", "accepts-two-interpreters",
)
CORE = ["antt-core", "--allow-native-ext", "nat", "--kernel"]


def check(directory):
    cache = directory / "cache"
    env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
    subprocess.run(["antt", "check", HERE / "src"], env=env, check=True)
    flags = [arg for claim in CLAIMS for arg in ("--show", f"{PROJECT}.{claim}")]
    report = subprocess.run(
        [*CORE, "both", *flags, cache], text=True, capture_output=True, check=True,
    ).stdout
    audits = [line for line in report.splitlines() if line.startswith("-- it rests on ")]
    if len(audits) != len(CLAIMS) or not all(line.endswith("; axioms: none") for line in audits):
        raise ValueError(report)
    print(f"PASS {len(CLAIMS)} compositional claims in both kernels, zero axioms", flush=True)

    core = subprocess.run(
        ["antt", "print", "--standalone", HERE / "src" / "Lib.antt", "third-projection"],
        env=env, text=True, stdout=subprocess.PIPE, check=True,
    ).stdout
    # The kernel already provides the native Nat datatype.
    core, count = re.subn(r'^data "Prim\.Native\.Nat\.ℕ"[^\n]*\n(?:  [^\n]*\n)+\n', "", core)
    if count != 1:
        raise ValueError("unexpected standalone native Nat declaration")
    baseline = directory / "baseline.core.antt"
    baseline.write_text(core)
    subprocess.run([*CORE, "both", baseline], check=True)

    items = core.splitlines(keepends=True)
    prefix = f'"{PROJECT}.third-projection.@unfolding"'
    body, = (i for i, line in enumerate(items) if line.startswith(f"{prefix} ="))
    signature, = (i for i, line in enumerate(items) if line.startswith(f"{prefix} :"))
    for name, line, old, new in (
        ("wrong-stage-readiness", body,
         "direct-target-ok compile-ready compiled-ok execute-ready interpret-ok\n",
         "direct-target-ok generate-ready compiled-ok execute-ready interpret-ok\n"),
        ("wrong-target-budget", signature,
         f'(run compiled-target ("{PROJECT}.execute" args) residual)',
         f'(run compiled-target ("{PROJECT}.execute" args) original)'),
        ("replace-observation", signature,
         f'("{PROJECT}.observed" outcome)\n',
         f'("{PROJECT}.observed" ("{PROJECT}.failed" (\\nat 1) (λ address. (\\nat 0))))\n'),
    ):
        original = items[line]
        if original.count(old) != 1:
            raise ValueError(f"{name} did not match exactly once")
        items[line] = original.replace(old, new)
        mutant = directory / f"{name}.core.antt"
        mutant.write_text("".join(items))
        items[line] = original
        for kernel in ("proved", "new"):
            trial = subprocess.run(
                [*CORE, kernel, mutant], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
            if trial.returncode != 1 or "third-projection.@unfolding" not in trial.stdout:
                raise ValueError(trial.stdout)
        print(f"PASS both kernels rejected {name}", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="bootstrap-composition-") as work:
        check(Path(work))
