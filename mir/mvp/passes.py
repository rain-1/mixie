"""Replay the pass laws and compile a small .rt ABI probe with Rattle's reference frontend."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from compile import MIR, run
from frontend import need

ROOT = MIR.parent / "out/passes"
REF = MIR.parent.parent / "rattle/rattle/reference"


def project(dest):
    # Keep the optional reference compiler's mounts out of the core MIR project.
    config = json.loads((REF / "antt-project.json").read_text())
    config["name"] = "PassProbe"
    config["mounts"] = {k: str((REF / v).resolve()) for k, v in config["mounts"].items()}
    config["mounts"].update(Mixer=str(MIR), RattleReference=str(REF))
    (dest / "src").mkdir(parents=True, exist_ok=True)
    (dest / "antt-project.json").write_text(json.dumps(config, indent=2))
    lib = dest / "src/Lib.antt"
    template = (MIR / "passes/Reference.antt.in").read_text()
    source = (MIR / "passes/paths.rt").read_text()
    lib.write_text(template.replace("@SOURCE@", json.dumps(source, ensure_ascii=False)))
    return lib


NEGATIVE_IMPORTS = """
from Mixer.Words use make
from RattleLanguage.Syntax use skip
from Mixer.StageLink use invoke
from Mixer.StageBytes use block
from Mixer.FrameArena use Arena
use Mixer.PassDP as D
use Mixer.DPInstall as I
"""

NEGATIVE = """

pub wrong-abi : C.signature (some (make 0 skip)) ≡
    C.signature (some (record (make 0 skip) { parameters = [] }))
wrong-abi = refl

pub too-wide : (m : Arena) → D.calls (I.grid false) (invoke 0 41 0) (block m.bs)
too-wide m = (m, 41, 0, omega, refl, refl)

pub wrong-law : C.Effects D.arena Paths.start Paths.paths.table
wrong-law = Paths.paths.sound Paths.accepted

pub bypass : Paths.refused.accepted ≡ true
bypass = refl
"""

CLAIMS = {
    "Mixer.PassChain": "chain certified effects restrict returning before after transfer",
    "Mixer.PassEffects": "entry dispatch analyze simplify outcomes",
    "Mixer.DPInstall": "identify selected checked fallback",
    "Mixer.PassDP": "stable agree correct checked optimize",
    "Mixer.PassPaths": ("dispatching recursive direct bridge accepted installed residual rollback "
                        "both executes original-unique unique"),
    "PassProbe": "preserved declarations abi committed",
}


def replay(env):
    claims = [f"{module}.{name}" for module, group in CLAIMS.items() for name in group.split()]
    flags = [arg for name in claims for arg in ("--show", name)]
    # --show includes the full transitive definitions, over 100 MB here.
    # Retain the checked signatures and dependency reports for the requested names.
    cmd = ["antt-core", "--kernel", "both", "--allow-native-ext", "nat,char,string",
           "-j", "3", *flags, env["ANTT_CACHE_DIR"]]
    report = {}
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, env=env) as process:
        previous = ""
        for line in process.stdout:
            if line.startswith("-- it rests on "):
                name = previous.split('"', 2)[1]
                report[name] = previous + line
            previous = line
        need(process.wait() == 0, "kernel replay failed")
    need(set(report) == set(claims) and
         all(item.rstrip().endswith("; axioms: none") for item in report.values()),
         "missing theorem or axiom in the proof dependencies")
    (ROOT / "proofs.txt").write_text("\n".join(report.values()))
    print(f"Both kernels checked {len(claims)} axiom-free declarations.", flush=True)


def reference(lib, env):
    def nf(name):
        return run("antt", "nf", "--step-limit", "500000000", lib, name, cwd=ROOT, env=env)

    mir = nf("emitted")
    prefix = "accepted (RattleReference.Encoding.BuiltIn.of_code 2 "
    suffix = " ∷ [])"
    need(mir.startswith(prefix) and mir.strip().endswith(suffix) and
         mir.count("RattleLanguage.Syntax.function 2 []") == 2, "expected two recursive calls at ID 2")
    transformed = nf("transformed")
    # The reference body has no removable dispatch. Compare printer output
    # as a regression check only. Preservation comes from PassProbe.preserved.
    body = mir.strip().removeprefix(prefix).removesuffix(suffix)
    need(transformed.strip() == f"accepted (some {body})", "reference function changed under simplification")
    observed = nf("observed")
    need(observed.strip() == "accepted (true, true, true, 50)", f"ABI probe changed: {observed[:400]}")
    (ROOT / "paths.mir").write_text(mir)
    (ROOT / "paths.after.mir").write_text(transformed)
    (ROOT / "observed.txt").write_text(observed)
    print("Reference Paths has ID 2, two u64 arguments and two self calls. "
          "The effect passes leave it unchanged. Words recovery declines.", flush=True)


def negative(env):
    # Run after replay. No failed drafts can enter the kernel input.
    with tempfile.TemporaryDirectory() as work:
        lib = project(Path(work))
        lib.write_text(NEGATIVE_IMPORTS + lib.read_text() + NEGATIVE)
        result = subprocess.run(["antt", "check", lib], text=True, capture_output=True, cwd=work, env=env)
        errors = result.stderr + result.stdout
        expected = {"wrong-abi": "TypeMismatch", "too-wide": "TacticRefused",
                    "wrong-law": "TypeMismatch", "bypass": "TypeMismatch"}
        need(result.returncode != 0 and "4 rejected, 0 with holes" in errors and
             all(f"{kind}: in `{name}`" in errors for name, kind in expected.items()),
             f"unexpected negative test results: {errors[:2000]}")
        print("Rejected changed ABI, out-of-domain call, stronger law and forced acceptance.")


def main():
    lib = project(ROOT)
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        run("antt", "check", lib.parent, cwd=ROOT, env=env)
        replay(env)
        reference(lib, env)
        negative(env)


if __name__ == "__main__":
    main()
