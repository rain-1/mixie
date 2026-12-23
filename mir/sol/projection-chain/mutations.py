"""Check that the packed projection proofs reject incorrect claims."""

import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from bootstrap import REPLAY_STEPS


def test(chain, env):
    cases = (
        (
            "Lib.antt",
            "execution = Run.run 1200 table",
            "execution = Run.run 0 table",
            "executed-actual",
        ),
        (
            "Threshold.antt",
            "Checked fs 0 m 0 n t (Result xs t 0 0 m)",
            "Checked fs 0 m 0 n t (Result xs t 0 1 m)",
            "transfer",
        ),
    )
    with TemporaryDirectory(prefix="projection-mutations-") as directory:
        for module, original, mutated, theorem in cases:
            project = Path(directory) / theorem
            shutil.copytree(chain, project)
            source = project / "src" / module
            contents = source.read_text()
            if contents.count(original) != 1:
                raise RuntimeError(f"expected one mutation site for {theorem} in {module}")
            source.write_text(contents.replace(original, mutated, 1))

            result = subprocess.run(
                ["antt", "check", "--step-limit", str(REPLAY_STEPS), project],
                env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            rejected = re.findall(r"^(.+):\d+:\d+: TypeMismatch: in `([^`]+)`",
                                  result.stdout, re.MULTILINE)
            errors = [(Path(p).resolve(), t) for p, t in rejected]
            if result.returncode != 1 or (source.resolve(), theorem) not in errors:
                raise RuntimeError(
                    f"expected {module} to reject {theorem} with TypeMismatch "
                    f"(exit {result.returncode})\n{result.stdout[-6000:]}"
                )
            print(f"{module} rejected {theorem} with TypeMismatch", flush=True)
