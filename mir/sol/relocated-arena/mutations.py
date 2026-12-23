"""Verify that AnTT rejects false byte claims about the analyzer's loader."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / "out" / "analyzer-native"
STEP_LIMIT = "400000000000"


def check_mutation(module, theorem, claim, replacement, expected_type):
    filename = module + ".antt"
    with tempfile.TemporaryDirectory(prefix="mixie-loader-mutation-") as directory:
        project = Path(directory)
        shutil.copy2(BUILD / "antt-project.json", project)
        shutil.copytree(BUILD / "src", project / "src")
        source = project / "src" / filename
        original = source.read_text(encoding="utf-8")
        if original.count(claim) != 1:
            raise RuntimeError(f"Expected exactly one mutation site in {filename}")
        mutated = original.replace(claim, replacement)
        source.write_text(mutated, encoding="utf-8")
        env = os.environ.copy()
        release = ROOT.parent / "rattle" / "antt" / "target" / "release"
        env["PATH"] = str(release) + os.pathsep + env.get("PATH", os.defpath)
        result = subprocess.run(
            ["antt", "check", "--step-limit", STEP_LIMIT, str(source)],
            env=env, encoding="utf-8", stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        if result.returncode != 1 or not re.search(
            rf"{re.escape(filename)}:\d+:\d+: TypeMismatch: [^\n]*`{theorem}`",
            result.stdout,
        ) or f"expected type `{expected_type}`" not in result.stdout:
            raise RuntimeError(
                f"Expected AnTT to reject {module}.{theorem}:\n{result.stdout}"
            )
        print(f"AnTT rejected {module}.{theorem} with TypeMismatch")


def main():
    check_mutation(
        "AnalyzerZero",
        "arena_block_zero",
        "(a.of_static 0 + i * 8 + j) ≡ encode 0 j",
        "(a.of_static 0 + i * 8 + j) ≡ encode 1 j",
        "bs (i * 8 + j) ≡ encode 1 j",
    )
    check_mutation(
        "AnalyzerImage",
        "image_block_byte",
        "(a.of_static 1 + i * 8 + j) ≡ encode (get_or returned i 0) j",
        "(a.of_static 1 + i * 8 + j) ≡ encode (suc (get_or returned i 0)) j",
        "bs (i * 8 + j) ≡ encode (suc (get_or returned i 0)) j",
    )


if __name__ == "__main__":
    main()
