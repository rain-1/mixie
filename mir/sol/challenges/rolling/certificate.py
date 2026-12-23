"""Check the exact generated rolling functions against fixed AnTT layouts."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CHALLENGES = HERE.parent
ROOT = CHALLENGES.parents[2]

PROJECT_NAME = "SolRollingGenerated"
SEEDS = {"climbing": (1, 1), "strides": (1, 1, 2)}
MODEL_CLAIMS = tuple(f"SolRolling.{name}" for name in (
    "climb_window", "stride_window", "climb_next_fits", "stride_next_fits",
    "stride_inner_fits",
))


def verify_candidate(name, expression, work, paths):
    """Check the supplied arena expression before passing it to the importer."""
    if name not in SEEDS:
        raise ValueError(f"unknown rolling candidate {name}")
    work = work.resolve()
    project = work / "project"
    src = project / "src"
    src.mkdir(parents=True, exist_ok=True)
    config = json.loads((HERE / "antt-project.json").read_text())
    config["name"] = PROJECT_NAME
    config["mounts"] = {
        module: str((HERE / location).resolve())
        for module, location in config["mounts"].items()
    }
    config["mounts"]["SolRolling"] = str(HERE)
    mixer = Path(config["mounts"]["Mixer"])
    language = json.loads((mixer / "antt-project.json").read_text())["mounts"]["RattleLanguage"]
    config["mounts"]["RattleLanguage"] = str((mixer / language).resolve())
    (project / "antt-project.json").write_text(json.dumps(config) + "\n")

    template = (HERE / "Generated.antt.in").read_text()
    (src / "Lib.antt").write_text(template + f"""
abbrev emitted : List Function
emitted = {expression.strip()}

pub {name}_exact : emitted ≡ {name}
{name}_exact = refl
""")
    cache = work / "cache"
    paths.run([paths.BIN / "antt", "check", "-j", "3", src],
              env=dict(os.environ, ANTT_CACHE_DIR=str(cache)))
    selected = [f"{PROJECT_NAME}.{claim}"
                for claim in ("climbing_step", "strides_step", "climbing_add",
                              "strides_adds", "counter_sub", f"{name}_exact")]
    paths.replay([cache], [*MODEL_CLAIMS, *selected],
                 work / "kernels.txt")


def check(work, paths):
    sys.path[:0] = [str(ROOT / "mir/mvp"), str(CHALLENGES)]
    from generate import generate

    for name, seeds in SEEDS.items():
        verify_candidate(name, generate(seeds), work / name, paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, help="retain the AnTT project and proof logs")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location(
        "paths", CHALLENGES.parent / "paths-source/check.py")
    paths = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(paths)
    if args.work_dir is not None:
        check(args.work_dir, paths)
    else:
        with tempfile.TemporaryDirectory(prefix="rolling-certificate-") as directory:
            check(Path(directory), paths)


if __name__ == "__main__":
    main()
