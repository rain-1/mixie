"""Check the Paths contract and export MIR from the selected Rattle frontend."""

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


PROJECT = Path(__file__).resolve().parent
MIR = PROJECT.parents[1]
ROOT = MIR.parent
RATTLE = ROOT.parent / "rattle"
BIN = RATTLE / "antt/target/release"
PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
OUT = ROOT / "out/sol/paths-source"
CRATE = "paths_source"
EXTENSIONS = "nat,char,string"
CONTRACT_CLAIMS = [
    f"SolPathsSource.Contract.{name}"
    for name in (
        "enumerates", "left_axis", "right_axis", "step", "fits",
        "addition_fits", "left_decreases", "right_decreases",
    )
]


def run(command, **kwargs):
    return subprocess.run(command, cwd=ROOT, text=True, check=True, **kwargs)


def output(command, **kwargs):
    return run(command, stdout=subprocess.PIPE, **kwargs).stdout


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_pin():
    revision = output(["git", "-C", RATTLE, "rev-parse", "HEAD"]).strip()
    require(revision == PIN, f"Rattle must be at {PIN}, found {revision}")
    require(not output(["git", "-C", RATTLE, "status", "--porcelain"]),
            "the pinned Rattle worktree must be clean")
    for tool in (BIN / "antt", BIN / "antt-core"):
        require(os.access(tool, os.X_OK), f"missing {tool}; see mir/WORKFLOW.md")


def replay(caches, claims, report, *, stock_axioms=False):
    flags = [arg for name in claims for arg in ("--show", name)]
    # The full verdict caches load these standard declarations. The named
    # claims below must still have empty transitive axiom dependencies.
    axioms = ["--allow-axioms", "Prim.Axiom.ac,Prim.Axiom.lem"] if stock_axioms else []
    with report.open("w", encoding="utf-8") as log:
        run([BIN / "antt-core", "--kernel", "both", "--allow-native-ext",
             EXTENSIONS, "-j", "3", *axioms, *flags, *caches], stdout=log)
    data = report.read_text(encoding="utf-8")
    require("kernel: new\n" in data and "kernel: proved\n" in data,
            f"missing dual-kernel verdict in {report}")
    for name in claims:
        report_line = re.search(
            rf'^"{re.escape(name)}"(?: \{{[^}}]*\}})? : [^\n]*\n'
            r'-- it rests on [^\n]*; axioms: none$',
            data, re.M,
        )
        require(report_line, f"missing axiom-free dependency report for {name} in {report}")
    print(f"Both kernels checked {len(claims)} named declarations with no axioms.",
          flush=True)
    return data


def check_contract(work):
    cache = work / "contract-cache"
    run([BIN / "antt", "check", "-j", "3", PROJECT / "src"],
        env=dict(os.environ, ANTT_CACHE_DIR=str(cache)))
    replay([cache], CONTRACT_CLAIMS, work / "contract-kernels.txt")


def reference(work):
    frontend = RATTLE / "rattle/reference"
    config = json.loads((frontend / "antt-project.json").read_text())
    config.update(name="SolPathsReference", src=".")
    config["mounts"] = {name: str((frontend / path).resolve())
                        for name, path in config["mounts"].items()}
    config["mounts"].update(Mixer=str(MIR), RattleReference=str(frontend.resolve()))
    project = work / "reference"
    project.mkdir()
    (project / "antt-project.json").write_text(json.dumps(config))
    probe = project / "Lib.antt"
    template = (PROJECT.parent / "frontend/Probe.antt.in").read_text()
    source = (PROJECT / "paths.rt").read_text()
    probe.write_text(template.replace("@SOURCE@", json.dumps(source, ensure_ascii=False)))
    for name in ("words", "emitted"):
        normal = output([BIN / "antt", "nf", "--no-cache", "-j", "3", "--step-limit",
                         "500000000", probe, name])
        require(normal.startswith("accepted ("), f"reference frontend refused {name}: {normal}")
        (work / f"reference-{name}.txt").write_text(normal)
    # The reference probe's name table identifies paths and its Words result.
    words = (work / "reference-words.txt").read_text()
    match = re.search(r"\((\d+), 112 ∷ 97 ∷ 116 ∷ 104 ∷ 115 ∷ \[\], (true|false)\)", words)
    require(match, "the reference frontend did not emit a function named paths")
    ident = match[1]
    emitted = (work / "reference-emitted.txt").read_text()
    function = re.search(
        rf"\bof_code {ident} (record .*?)(?= ∷ of_\w+ \d+ | ∷ \[\]\)\s*$)",
        emitted,
    )
    require(function and "; body = " in function[1], f"missing reference body {ident}")
    calls = re.findall(r"\bcall \d+ \(function (\d+) \[\]\)",
                       function[1].replace("RattleLanguage.Syntax.", ""))
    require(calls == [ident, ident], f"expected two recursive calls to reference ID {ident}")
    (work / "reference-paths.txt").write_text(function[1] + "\n")
    compare(work, "reference", function[1])


def logic_flags(work, *, project_libraries=None):
    """Use the pinned Linux logic in compiler order, then the requested project modules."""
    rattle = RATTLE / "rattle"
    bazel = (rattle / "bazel/BUILD.bazel").read_text()
    libraries = {}
    antt_roots = {"std": "lib", "native": "lib/native", "reals": "lib/reals",
                  "text": "lib/native-text", "collections": "port/collections",
                  "seplogic": "port/seplogic"}
    for group in ("compiler_logic", "stated_logic", "logic", "linux_logic"):
        rule = bazel.split(f'name = "{group}",', 1)[1].split("\n)", 1)[0]
        for label, name in re.findall(r'"//([^"]+)": "([^"]+)"', rule):
            if label.startswith("antt:"):
                folder = rattle / "antt" / antt_roots[name]
            elif name == "RattleCallTable":
                folder = rattle / "build/call-table"
            else:
                folder = rattle / label
            libraries[name] = folder / "src"
    libraries.update(
        RattleLanguageTests=rattle / "logic/semantics/language/tests/src",
        Mixer=MIR / "src",
    )
    libraries.update(project_libraries or {"SolPathsSource": PROJECT / "src"})
    hashes = work / "logic.hashes"
    flags = ["--logic-hashes", hashes]
    with hashes.open("w", encoding="utf-8") as log:
        for name, folder in libraries.items():
            files = sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*.antt"))
            require(files, f"missing AnTT sources for {name} under {folder}")
            run(["bash", rattle / "bazel/hash_library.sh", name, folder, *files], stdout=log)
            flags.extend(("--logic", f"{name}={folder}"))
    return flags


def compare(work, frontend, function):
    """Write a textual comparison while keeping the raw quote in its own file."""
    # Split long pretty-printer lines around MIR statements to keep the diff readable.
    def lines(body):
        body = re.sub(r'"RattleLanguage\.Syntax\.([^"]+)"', r"\1", body)
        body = body.replace("RattleLanguage.Syntax.", "").replace(r"\nat ", "")
        return re.sub(r'\s+(?=\(+"?(?:seq|block|cond|call|with_storage|assign|return)\b)',
                      "\n  ", body).splitlines(keepends=True)

    benchmark = MIR / "ten/paths.mir"
    diff = difflib.unified_diff(lines(benchmark.read_text()), lines(function.strip() + "\n"),
                               "mir/ten/paths.mir", f"{frontend} Paths function")
    (work / f"{frontend}-paths.diff").write_text("".join(diff))


def production(work, rattle):
    logic = logic_flags(work)

    def command(name, artifact, *args):
        return [rattle, name, "--crate-name", CRATE, "--threads", "3",
                "--output", artifact, *logic, *args]

    def step(name, artifact, *args):
        print(f"Rattle {name}", flush=True)
        run(command(name, artifact, *args))

    source = PROJECT / "paths.rt"
    specs = ("--antt", f"Lib.antt={PROJECT / 'specs/Lib.antt'}")
    proofs = ("--antt", f"Lib.antt={PROJECT / 'proofs/Lib.antt'}",
              "--antt", f"Invariants.antt={PROJECT / 'proofs/Invariants.antt'}")
    contracts = work / "paths.contracts"
    theorem = work / "paths.theorem"
    verdict = work / "paths.verdict.mir"
    step("contracts", contracts, *specs, source)
    step("theorem", theorem, "--contracts", contracts, *proofs, source)
    step("verdict", verdict, "--mir", theorem)
    require(verdict.stat().st_size > 0, "Rattle emitted an empty MIR verdict")
    require(not Path(f"{verdict}.axioms").exists(), "Rattle reported verdict axioms")

    quote = f"Quoted-{CRATE}"
    function = f"Rattle-{CRATE}-crate-src.paths"
    caches = [Path(f"{artifact}.cache") for artifact in (contracts, theorem, verdict)]
    clauses = [f"Rattle-{CRATE}-contracts.paths-{clause}"
               for clause in ("requires-as-written", "ensures-as-written")]
    claims = ["Program.theorem", f"Program.{CRATE}-is_same",
              f"Rattle-{CRATE}-crate-theorems.paths", f"Rattle-{CRATE}-crate-goals.paths-size",
              *clauses, f"{quote}.code", function]
    listing = replay(caches, claims, work / "verdict-kernels.txt", stock_axioms=True)
    exports = work / "verdict-quoted.core.antt"
    exports.write_text(output([BIN / "antt", "print", caches[-1] / f"{quote}.oantt"]))
    require(f'"{quote}.code" =' in exports.read_text(), "missing verdict crate quotation")
    body = re.search(rf'^"{re.escape(function)}" = (.+)$', listing, re.M)
    require(body, "the checked listing did not print the Paths function body")
    quoted_bodies = re.findall(rf'^"{re.escape(quote)}\.function-\d+" = (.+)$',
                               listing, re.M)
    require(body[1] in quoted_bodies, "the named Paths body is missing from the verdict quotation")
    (work / "verdict-paths.txt").write_text(body[0] + "\n")
    compare(work, "verdict", body[1])

    mutation = work / "wrong-axis"
    mutation.mkdir()
    wrong = mutation / source.name
    original = source.read_text()
    changed = original.replace("return 1;", "return 2;", 1)
    require(changed != original, "the wrong-axis mutation did not change the source")
    wrong.write_text(changed)
    wrong_contracts = mutation / contracts.name
    wrong_theorem = mutation / theorem.name
    step("contracts", wrong_contracts, *specs, wrong)
    refusal = subprocess.run(command("theorem", wrong_theorem, "--contracts", wrong_contracts,
                                     *proofs, wrong),
                             cwd=ROOT, text=True, capture_output=True)
    report = mutation / "theorem.txt"
    message = refusal.stderr + refusal.stdout
    report.write_text(message)
    require(refusal.returncode == 1 and "returns" in message and "paths" in message
            and not wrong_theorem.exists(), f"expected a Paths return proof refusal in {report}")
    print("Production theorem rejected the wrong axis result.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", action="store_true",
                        help="run the standalone contract checks and the reference frontend probe")
    parser.add_argument("--rattle", type=Path,
                        default=Path(os.environ.get("RATTLE_BIN", RATTLE / "rattle/build/rattle")),
                        help="production compiler from the pin (defaults to RATTLE_BIN when set)")
    args = parser.parse_args()
    check_pin()
    if not args.reference:
        require(os.access(args.rattle, os.X_OK),
                f"no production verifier at {args.rattle}; use --rattle for a pinned build")
    OUT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="reference-" if args.reference else "production-", dir=OUT))
    print(f"Run directory {work.relative_to(ROOT)}", flush=True)
    run_info = (f"Mixie {output(['git', 'rev-parse', 'HEAD']).strip()}\n"
                f"Rattle {PIN}\n")
    if not args.reference:
        digest = hashlib.sha256()
        with args.rattle.open("rb") as binary:
            for chunk in iter(lambda: binary.read(1 << 20), b""):
                digest.update(chunk)
        run_info += f"Production verifier {args.rattle.resolve()}\nSHA256 {digest.hexdigest()}\n"
    (work / "revisions.txt").write_text(run_info)
    check_contract(work)
    if args.reference:
        reference(work)
    else:
        production(work, args.rattle.resolve())
    (work / "passed").touch()
    print(f"Completed the {'reference' if args.reference else 'production'} run.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Paths check failed: {error}")
