"""Bootstrap, serialize and independently recheck the Words compiler."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

import image
from compile import HERE, MIR, build, project, publish, recheck, run
from frontend import need

DEST = MIR.parent / "out/stage"


def manifest(generator, compiler):
    return """use Mixer.StageProgram as Pipeline
from Mixer.Words use Same
from std.Bool use true
from std.Path use refl, ◌≡◌
""" + image.load(compiler) + f"""
abbrev pub saved-generator : Stage.Tree
saved-generator = {image.term(generator.read_text())}

pub booted : saved-generator ≡ Stage.boot
booted = refl

pub regenerates : Stage.run saved-generator Stage.M ≡ saved-generator
regenerates = refl

pub derives : Stage.run saved-generator WordStage.interpreter ≡ stored
derives = refl
"""


def reject(text, old, new, theorem, env, diagnostic="TypeMismatch"):
    bad = text.replace(old, new)
    need(bad != text, "missing mutation site")
    reject_proof(bad, theorem, env, diagnostic)


def reject_proof(bad, theorem, env, diagnostic="TypeMismatch"):
    with tempfile.TemporaryDirectory() as work:
        lib = project(Path(work), bad)
        lib.write_text(bad)
        r = subprocess.run(["antt", "check", lib.parent], capture_output=True, text=True, env=env)
        errors = r.stdout + r.stderr
        need(r.returncode == 1 and f"{diagnostic}: in `{theorem}`" in errors,
             errors[-1300:])
    print(f"Rejected a mutation at {theorem}.")


def main():
    DEST.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as cache, tempfile.TemporaryDirectory(dir=DEST) as tmp:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        generator = Path(tmp) / "generator.tree"
        compiler = Path(tmp) / "compiler.tree"
        for path, module, term in [(generator, "Stage", "boot"), (compiler, "StageWords", "generated")]:
            path.write_text(run("antt", "nf", "--whole", MIR / "src" / (module + ".antt"), term, env=env))
        text = manifest(generator, compiler)
        lib = project(DEST, text)
        lib.write_text(text)
        run("antt", "check", lib.parent, env=env)
        # Checking a lone file can cache only its imports. Require the whole project.
        run("antt", "check", MIR / "src", env=env)
        name = json.loads((DEST / "antt-project.json").read_text())["name"]
        proofs = [name + "." + x for x in ("booted", "regenerates", "derives", "works")]
        proofs.extend(["Mixer.Stage.fixed", "Mixer.Stage.executes", "Mixer.StageProgram.correct",
                       "Mixer.SummaryWords.generated-correct"])
        proofs.extend("Mixer.StageTests." + x for x in ("addition", "multiplication", "reject"))
        checks = {"fibonacci": (["10", "0"], 55), "sum": (["4", "0", "7", "2", "3", "8"], 20)}
        for key in checks:
            build(HERE / "examples" / (key + ".word"), DEST / key, env, compiler)
        recheck(cache, [DEST / key for key in checks], extra=("works",), include=proofs)
        for key, (args, answer) in checks.items():
            for exe in ("candidate", "interpreted"):
                need(int(run(DEST / key / exe, *args)) == answer, f"{key} mismatch")
        # Only pollute the disposable cache with failed statements after rechecking.
        reject(text, "Syntax.add", "Syntax.mul", "genuine", env)
        reject(text, "saved-generator = Stage.later Stage.select",
               "saved-generator = Stage.later Stage.pair", "booted", env)
        for key in checks:
            publish(DEST / key)
        for path in (generator, compiler):
            path.replace(DEST / path.name)
    print("Both images verified. Saved compiler passed recursion and memory tests.")
    print(DEST / "compiler.tree")


if __name__ == "__main__":
    main()
