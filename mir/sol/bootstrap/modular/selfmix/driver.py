"""Self-apply mix in AnTT, isolate the emitted stages, and replay the proof graph."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import sys

from images import arithmetic, module, parse, syntax

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "incremental"))
import verify
from definitions import command, project, require


def workspace(root, modules, body=""):
    """Build a fresh AnTT project containing only the named modules and std."""
    project(root, "SelfMix")
    src = root / "src"
    for path in modules:
        shutil.copyfile(path, src / path.name)
    (src / "Lib.antt").write_text("".join(f"pub mod {p.stem}\n" for p in modules) + body)


def normalize(root, name, file="Lib"):
    result = command("antt", "nf", "-j", "1", "--whole", root / f"src/{file}.antt",
                     name, cache=root / "cache")
    return parse(result.stdout)


def bootstrap(work, out):
    src = HERE / "src"
    root = work / "bootstrap"
    workspace(root, [src / "Machine.antt", src / "Mix.antt"])
    image = normalize(root, "generator", "Mix")
    (out / "Generator.antt").write_text(module({"image": image}))


def compile_clients(work, out):
    src = HERE / "src"
    root = work / "generate"
    workspace(root, [src / "Machine.antt", out / "Generator.antt", src / "Clients.antt"], """
from SelfMix.Machine use Tree, run
from SelfMix.Generator use image
from SelfMix.Clients use cursor, reader

abbrev pub cursor-code : Tree
cursor-code = run image cursor

abbrev pub reader-code : Tree
reader-code = run image reader
""")
    programs = {name: normalize(root, name) for name in ("cursor-code", "reader-code")}
    (out / "Compilers.antt").write_text(module(programs))


@dataclass
class Job:
    name: str
    interpreter: str
    static: tuple
    names: list | None
    tree: tuple | str
    printed: str


class Compilers:
    """AnTT runs the saved programs without access to Mix, Generator or Clients."""
    def __init__(self, work, out):
        self.root = work / "specialize"
        self.jobs = []
        workspace(self.root, [HERE / "src/Machine.antt", out / "Compilers.antt"], """
from SelfMix.Machine use Tree, run, cell, num
from SelfMix.Compilers use cursor-code, reader-code
""")

    def request(self, name, interpreter, static, names=None):
        require(name not in {j.name for j in self.jobs}, "duplicate residual")
        with (self.root / "src/Lib.antt").open("a") as source:
            print(f"\nabbrev pub {name} : Tree\n"
                  f"{name} = run {interpreter}-code ({syntax(static)})", file=source)
        tree = normalize(self.root, name)
        printed = arithmetic(tree, names)
        self.jobs.append(Job(name, interpreter, static, names, tree, printed))
        return printed

    def cursor(self, width, step):
        return "(" + self.request("advance-code", "cursor", (width, step)) + ")"

    def word(self, names, start, width, radix):
        return self.request(f"word-{start}", "reader", (start, (width, radix)), names)

    def save(self, out):
        jobs = {j.name: j.tree for j in self.jobs}
        require(set(jobs) == {"advance-code", "word-0", "word-8", "word-16", "word-24"},
                "missing or unexpected compiler requests")
        (out / "Residuals.antt").write_text(module(jobs))


def job_laws(job):
    name, i = job.name, job.interpreter
    static = f"({syntax(job.static)})"
    if job.names is None:
        args, binders, dynamic = "p", "(p : ℕ)", "(num p)"
    else:
        bs = " ".join(job.names)
        args, binders = bs + " tail", f"({bs} : ℕ) (tail : Tree)"
        dynamic = "".join(f"(cell (num {b}) " for b in job.names) + "tail" + ")" * len(job.names)
    return f"""
pub compiled-{name} : run {i}-code {static} ≡ {name}
compiled-{name} = refl

pub direct-{name} : specialize {i} {static} ≡ {name}
direct-{name} = refl

pub semantics-{name} : (x : Tree) → run {name} x ≡ execute {i} {static} x
semantics-{name} x = refl

pub printed-{name} : {binders} →
    run {name} {dynamic} ≡ num ({job.printed})
printed-{name} {args} = refl
"""


def laws(jobs):
    return f"""from Prim.Native.Nat use ℕ, ◌+◌, ◌*◌
from std.Path use ◌≡◌, refl
from SelfMix.Machine use Tree, cell, num, execute, run
from SelfMix.Mix use specialize, mix, generator
from SelfMix.Clients use cursor, reader
from SelfMix.Generator use image
from SelfMix.Compilers use cursor-code, reader-code
from SelfMix.Residuals use {', '.join(j.name for j in jobs)}

pub export-law : generator ≡ image
export-law = refl

pub bootstrap-law : run image mix ≡ image
bootstrap-law = refl

pub cursor-law : run image cursor ≡ cursor-code
cursor-law = refl

pub cursor-direct : specialize mix cursor ≡ cursor-code
cursor-direct = refl

pub reader-law : run image reader ≡ reader-code
reader-law = refl

pub reader-direct : specialize mix reader ≡ reader-code
reader-direct = refl
""" + "".join(map(job_laws, jobs))


def prove(work, out):
    src = HERE / "src"
    root = work / "proof"
    files = [src / f"{m}.antt" for m in ("Machine", "Mix", "Clients")]
    exports = [out / f"{m}.antt" for m in ("Generator", "Compilers", "Residuals", "Laws")]
    workspace(root, files + exports)
    lib = root / "src/Lib.antt"
    original = (src / "Lib.antt").read_text()
    lib.write_text("".join(f"pub mod {p.stem}\n" for p in exports) + original)
    names = [prefix + line.split()[1]
             for prefix, path in [("SelfMix.", lib), ("SelfMix.Laws.", out / "Laws.antt")]
             for line in path.read_text().splitlines() if line.startswith("pub ") and " : " in line]
    require(len(names) == 34 and len(set(names)) == len(names), "missing self-application laws")
    return audit(root, names)


def audit(root, names):
    cache, log = root / "cache", root / "audit.log"
    command("antt", "check", "-j", "1", root / "src", cache=cache)
    verify.audit(cache, names, log)
    modules = len(list(cache.glob("*.oantt")))
    count = verify.scale.items(log.read_text(), modules)
    return dict(modules=modules, items=count, claims=names, kernels=["new", "proved"])


def example(work, image):
    root = work / "example"
    workspace(root, [HERE / "src/Machine.antt", image], (HERE / "Example.antt").read_text())
    return audit(root, ["SelfMix." + n for n in
                        ("shape", "correct", "preserves", "recursive-code", "six-times")])


def run(work, replay=False):
    out = work / "export"
    work.mkdir(parents=True)
    out.mkdir()
    if replay:
        shutil.copyfile(HERE / "results/Generator.antt", out / "Generator.antt")
    else:
        bootstrap(work, out)
    compile_clients(work, out)
    compilers = Compilers(work, out)
    report = verify.execute(work / "joint", work / "state", "direct", "cold", reducer=compilers)
    require(report["hits"] == [] and report["restored"] == 0, "unexpected cached result")
    compilers.save(out)
    (out / "Laws.antt").write_text(laws(compilers.jobs))
    checks = prove(work, out)
    keys = ("kernels", "modules", "items", "claims", "law_count",
            "objects", "statements", "laws", "sources")
    receipt = {
        "selfmix": checks,
        "independent": example(work, out / "Generator.antt"),
        "joint": {k: report[k] for k in keys},
        "exports": {p.name: verify.digest(p) for p in sorted(out.glob("*.antt"))},
    }
    (out / "receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return receipt


def compare(work):
    out = work / "export"
    reviewed = HERE / "results"
    require({p.name for p in out.iterdir()} == {p.name for p in reviewed.iterdir()},
            "different export set")
    for path in out.iterdir():
        require(path.read_bytes() == (reviewed / path.name).read_bytes(),
                f"changed export: {path.name}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path, help="new directory for isolated builds")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--replay", action="store_true", help="start from the saved generator")
    mode.add_argument("--example", action="store_true", help="only run the standalone clients")
    args = cli.parse_args()
    work = args.work.resolve()
    if args.example:
        work.mkdir(parents=True)
        result = example(work, HERE / "results/Generator.antt")
    else:
        result = run(work, args.replay)
        compare(work)
    print(json.dumps(result, indent=2))
