"""Build stock and instrumented antt-core from a disposable sibling checkout copy."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]

# Count argument values at the entry that actually uses them.
ENTRIES = {
    "eval": {
        "normal": "usize::from(eager)",
        "reduce": "10 + usize::from(eager)",
        "head": "12 + usize::from(eager)",
        "operation": "14 + usize::from(strict)",
    },
    "conv": {"eq": "2", "eq_opened": "3"},
    "env": {"lookup": "4 + if i < e.vals.len() { usize::from(i != 0) } "
                      "else { 2 + usize::from(i != e.vals.len()) }"},
    "check": {"infer_literal": "8"},
    "load": {"literal": "9"},
}


def instrument(source_root):
    proved = source_root / "kernels/proved"
    kernel = proved / "kernel/src"
    for module, functions in ENTRIES.items():
        path = kernel / (module + ".rs")
        source = path.read_text()
        for name, operation in functions.items():
            source, count = re.subn(
                rf"(^[ \t]*(?:pub )?fn {name}\([^\n]*?\{{\n)",
                rf"\g<1>    let _profile = crate::live_probe::enter({operation});\n",
                source, flags=re.MULTILINE,
            )
            if count != 1:
                raise ValueError(f"Expected exactly one match for {path}:{name}, got {count}")
        path.write_text(source)
    shutil.copyfile(HERE / "probe.rs", kernel / "live_probe.rs")
    lib = kernel / "lib.rs"
    with lib.open("a") as out:
        out.write("\npub mod live_probe;\n")
    with (proved / "src/lib.rs").open("a") as out:
        out.write("\npub use antt_proved_kernel::live_probe::flush as flush_live_probe;\n")
    driver = source_root / "crates/antt-core/src/lib.rs"
    source = driver.read_text()
    exit_marker = "    std::process::exit(0)"
    if source.count(exit_marker) != 1:
        raise ValueError("Expected one successful process exit in antt-core")
    driver.write_text(source.replace(exit_marker, "    antt_proved::flush_live_probe();\n" + exit_marker))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--antt-root", type=Path, default=ROOT.parent / "rattle/antt")
    parser.add_argument("--work-dir", type=Path, default=ROOT / "out/live2")
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    (work / "tmp").mkdir(exist_ok=True)
    source = work / "antt"
    shutil.copytree(args.antt_root, source, ignore=shutil.ignore_patterns(
        "target", ".git", "mathlib", "docs", "bench", "port", "editors",
    ), symlinks=True)
    env = dict(os.environ, TMPDIR=str(work / "tmp"), CARGO_TARGET_DIR=str(work / "target"))
    for name in ("stock", "profiled"):
        if name == "profiled":
            instrument(source)
        subprocess.run(["cargo", "build", "--release", "--offline", "--locked", "-p", "antt-core"],
                       cwd=source, env=env, check=True)
        shutil.copy2(work / "target/release/antt-core", work / name)


if __name__ == "__main__":
    main()
