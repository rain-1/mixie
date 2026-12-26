"""Send generated programs and their independently printed input terms to Rattle."""
import importlib.util
import hashlib
import json
import os
import subprocess
from pathlib import Path
import tempfile

from results import LEGACY_CLAIMS, SHADOW_CLAIMS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT/"out/mini-antt"

spec = importlib.util.spec_from_file_location("paths", ROOT/"mir/sol/paths-source/check.py")
paths = importlib.util.module_from_spec(spec)
spec.loader.exec_module(paths)


def verify(work):
    compiler = Path(os.environ.get("RATTLE_BIN", ROOT/".tools/rattle")).resolve()
    os.environ["PATH"] = str(paths.BIN) + os.pathsep + os.environ["PATH"]
    os.environ["TMPDIR"] = str(work)
    programs, laws = work/"MiniProgram", work/"MiniLaws"
    programs.mkdir()
    laws.mkdir()
    (programs/"Lib.antt").write_text((HERE/"Prelude.antt").read_text() + (OUT/"terms.antt").read_text())
    (laws/"Lib.antt").write_text((HERE/"Laws.antt").read_text())
    flags = paths.logic_flags(work, project_libraries={"MiniProgram": programs, "MiniLaws": laws})

    def step(stage, artifact, *args, rejection=None):
        print(stage, flush=True)
        cmd = [compiler, stage, "--crate-name", "mini_walk", "--threads", "2",
                "--output", artifact, *flags, *args]
        if rejection is None:
            paths.run(cmd)
            return
        result = subprocess.run(cmd, text=True, capture_output=True, cwd=ROOT)
        diagnostic = result.stderr + result.stdout
        goal, control, log = rejection
        (work/log).write_text(diagnostic)
        paths.require(result.returncode == 1 and goal in diagnostic,
                      diagnostic[:1200])
        print(f"PASS {control}", flush=True)

    source = OUT/"compiled.rt"
    contract, theorem, verdict = (work/f"walk.{x}" for x in ("contracts", "theorem", "verdict.mir"))
    step("contracts", contract, "--antt", f"Lib.antt={HERE/'Specs.antt'}", source)
    step("theorem", theorem, "--contracts", contract,
         "--antt", f"Lib.antt={HERE/'Proofs.antt'}",
         "--antt", f"Invariants.antt={HERE/'Invariants.antt'}", source)
    step("verdict", verdict, "--mir", theorem)
    paths.require(verdict.stat().st_size and not Path(f"{verdict}.axioms").exists(), "no clean verdict")
    claims = LEGACY_CLAIMS + SHADOW_CLAIMS
    report = paths.replay([Path(f"{p}.cache") for p in (contract, theorem, verdict)], claims,
                          work/"kernels.txt", stock_axioms=True)
    wrong = work/"wrong.rt"
    text = source.read_text()
    paths.require(text.count("+ 3)") == 1, "changed mutation site")
    wrong.write_text(text.replace("+ 3)", "+ 4)"))
    step("theorem", work/"wrong.theorem", "--contracts", contract,
         "--antt", f"Lib.antt={HERE/'Proofs.antt'}",
         "--antt", f"Invariants.antt={HERE/'Invariants.antt'}", wrong,
         rejection=("walk-loop-i-preserved-goal", "wrong update rejected", "rejection.txt"))
    wrong_shadow = work/"wrong-shadow.rt"
    paths.require(text.count("let v2 = 7u128;") == 1, "changed shadow mutation site")
    wrong_shadow.write_text(text.replace("let v2 = 7u128;", "let v2 = 8u128;"))
    step("theorem", work/"wrong-shadow.theorem", "--contracts", contract,
         "--antt", f"Lib.antt={HERE/'Proofs.antt'}",
         "--antt", f"Invariants.antt={HERE/'Invariants.antt'}", wrong_shadow,
         rejection=("shadow-returns-goal", "wrong shadow constant rejected", "shadow-rejection.txt"))
    lines = report.splitlines()
    audit = {lines[i-1].split('"')[1]: line for i, line in enumerate(lines)
             if line.startswith("-- it rests on ")}
    paths.require(set(audit) == set(claims), "incomplete replay")
    files = [source, OUT/"walk.scm", OUT/"indexed-fast.scm", OUT/"shadow.scm", OUT/"terms.antt",
             programs/"Lib.antt", verdict, compiler]
    data = dict(audit=audit, control="rejected +4 for +3", shadow_control="rejected 8 for 7",
                sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (OUT/"verdict.json").write_text(json.dumps(data, indent=2)+"\n")


if __name__ == "__main__":
    directory = Path(tempfile.mkdtemp(dir=OUT, prefix="verification-"))
    print(directory, flush=True)
    verify(directory)
