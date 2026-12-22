"""Mount the exact backend and proof dependencies from the sibling checkout."""
import argparse
import json
from pathlib import Path
import shutil

MIR = Path(__file__).resolve().parents[1]
RATTLE = MIR.parents[1] / "rattle/rattle"
BOOT = RATTLE / "bootstrap"


def prepare(dest, packed):
    proof = BOOT / "proof"
    config = json.loads((proof / "antt-project.json").read_text())
    config["name"] = "Build"
    config["mounts"] = {name: str((proof / path).resolve()) for name, path in config["mounts"].items()}
    config["mounts"].update(Mixer=str(MIR), RattleMiniProof=str(proof),
                            RattleCallTable=str(RATTLE / "logic/linux/table"),
                            RattleLinuxHost=str(RATTLE / "logic/linux/host"),
                            RattleLanguageTests=str(RATTLE / "logic/semantics/language/tests"))
    src = dest / "src"
    src.mkdir(parents=True, exist_ok=True)
    (dest / "antt-project.json").write_text(json.dumps(config, indent=2))
    if not packed:
        shutil.copy(MIR / "native/Whole.antt", src)
        (src / "Lib.antt").write_text("pub mod Whole\n")


def options(*, analyzer=False):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    if analyzer:
        modes.add_argument("--analyzer", action="store_true", help="recheck the optimizer image")
    modes.add_argument("--packed", action="store_true", help="use the recursive packed evaluator")
    args = parser.parse_args()
    args.dest = MIR.parent / "out" / ("packed-native" if args.packed else "native")
    args.root = "Observed" if args.packed else "Exit"
    if analyzer and args.analyzer:
        args.dest = MIR.parent / "out/analyzer-native"
        args.root = "AnalyzerRuns"
    return args
