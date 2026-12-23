"""Recheck the generated project and its dependencies with both AnTT kernels."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from build import LIMIT
from project import MIR, options


def main():
    args = options(analyzer=True)
    names = ("Build.EndToEnd.kernel", "Build.Exit.normal_exit")
    if args.analyzer:
        names = ("Build.Checked.executable", "Build.AnalyzerRuns.runs",
                 "Build.AnalyzerRuns.replay", "Build.Analyzer.mir-correct",
                 "Build.Client.correct-layout", "Build.Analyzer.frame-contracts",
                 "Build.Analyzer.fixed", "Build.Analyzer.one-bit",
                 "Build.AnalyzerTest.checked", "Build.AnalyzerTest.first",
                 "Build.AnalyzerTest.second", "Build.AnalyzerTest.optimized",
                 "Build.AnalyzerTest.original", "Build.AnalyzerTest.first-return",
                 "Build.AnalyzerTest.second-return", "Build.AnalyzerTest.first-readback",
                 "Build.AnalyzerTest.second-readback", "Build.AnalyzerTest.first-decode",
                 "Build.AnalyzerTest.second-decode", "Build.AnalyzerTest.first-only",
                 "Build.AnalyzerTest.second-only", "Build.AnalyzerTest.first-all-readback",
                 "Build.AnalyzerTest.second-all-readback", "Build.AnalyzerLoader.loaded",
                 "Build.AnalyzerLoader.blocks", "Build.AnalyzerLoader.image_position",
                 "Build.AnalyzerLoader.arena_position", "Build.AnalyzerSafety.first",
                 "Build.AnalyzerSafety.second", "Build.AnalyzerZero.arena_block_zero",
                 "Build.AnalyzerImage.image_block_byte", "Build.AnalyzerImage.loaded_image",
                 "Build.AnalyzerLaunch.outcomes", "Build.AnalyzerLaunch.runs-legal",
                 "Build.AnalyzerExit.normal_exit", "Build.AnalyzerEntry.arena_pointer",
                 "Build.AnalyzerEntry.image_pointer", "Build.AnalyzerEntry.wrapper_ready",
                 "Build.AnalyzerReads.load_initial_word", "Build.AnalyzerReads.decoded_word",
                 "Build.AnalyzerSupply.iteration_budget", "Build.AnalyzerVerify.iteration_budget",
                 "Build.AnalyzerCall.first_canonical", "Build.AnalyzerInit.initialize",
                 "Build.AnalyzerCompare.compare_budget", "Build.AnalyzerLoop.each_budget",
                 "Build.AnalyzerSecond.second_client", "Build.AnalyzerStack.ready",
                 "RelocatedAnalyzerTest.replay", "LoadedOptimizer.loaded",
                 "LoadedOptimizer.Final.execution", "LoadedOptimizer.Final.ready",
                 "LoadedOptimizer.Final.runs_as", "LoadedOptimizer.Final.normal_exit")
    if args.packed:
        # observed depends on normal_exit, including its entire closure.
        names = ("Build.EndToEnd.kernel", "Build.EndToEnd.generated",
                 "Build.Trace.coverage", "Build.Observed.observed")
    extra = MIR / "sol/relocated-arena/loaded" if args.analyzer else None
    recheck(args.dest, args.root, names, extra)


def recheck(dest, root, names, extra=None):
    # A surface-file check alone need not cache its root. Seed an isolated
    # directory with just its dependencies, then check the project there.
    # Both kernels will recheck *all* these artifacts, including the seeds.
    xdg = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    cache = Path(os.environ.get("ANTT_CACHE_DIR") or xdg / "antt")
    report = json.loads(subprocess.check_output(
        ["antt", "report", "--step-limit", LIMIT, f"src/{root}.antt"], cwd=dest))
    if report["verdict"] != "accepted":
        raise RuntimeError(report["verdict"])
    with tempfile.TemporaryDirectory() as work:
        for module in report["modules"]:
            path = cache / (module["name"] + ".oantt")
            if path.is_file():
                shutil.copyfile(path, Path(work) / path.name)
        env = dict(os.environ, ANTT_CACHE_DIR=work)
        for folder in (dest, extra) if extra else (dest,):
            project = subprocess.run(["antt", "check", "--step-limit", LIMIT, "-j", "3", "src"],
                                     env=env, cwd=folder, text=True, capture_output=True)
            if project.returncode:
                raise RuntimeError(project.stdout + project.stderr)
        print("Rechecking the generated native project with both kernels.", flush=True)
        # Match Rattle bootstrap/recheck/recheck.sh. Unrelated library
        # declarations use classical axioms. Demand empty axiom lists
        # for the complete dependency closures of all conclusions.
        show = [flag for name in names for flag in ("--show", name)]
        cmd = ["antt-core", "--kernel", "both", "--step-limit", LIMIT,
               "--allow-native-ext", "nat,char,string", "--allow-axioms",
               "Prim.Axiom.lem,Prim.Axiom.ac", "-j", "4", *show, work]
        clean = []
        # The listings include hundreds of MB of proof terms.
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
            for line in proc.stdout:
                if line.startswith(b"-- it rests on "):
                    clean.append(line.rstrip().endswith(b"; axioms: none"))
                    print(line.decode().strip(), flush=True)
                elif line.startswith((b"checked:", b"kernel:", b"passed", b"native extensions")):
                    print(line.decode().strip(), flush=True)
            if proc.wait():
                raise subprocess.CalledProcessError(proc.returncode, cmd)
        if clean != [True] * len(names):
            raise RuntimeError("missing theorem or axiom in a native proof dependency")
        print("Both kernels checked the source and native conclusions without axioms.")


if __name__ == "__main__":
    main()
