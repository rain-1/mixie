"""Generate and independently replay fold laws, then reject a wrong batch."""

from pathlib import Path
import subprocess
import sys
import tempfile

from generate import derive

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "instrtable"))
from common import HERE as TABLE, antt, antt_core, audited
import json

FIXTURE = """
from Prim.Native.Nat use ℕ, zero, suc, ◌+◌, ◌*◌
from std.List use List, [], ◌∷◌

abbrev weighted : List ℕ → ℕ
weighted [] = suc zero
weighted (elem ∷ rest) = 2 * elem + 3 * (weighted rest + 1)
"""


def main():
    for width in (0, 1, 17, -1, True):
        assert derive(FIXTURE, "weighted", width) is None
    for mutant in (
        FIXTURE.replace("weighted rest", "weighted elem"),
        FIXTURE.replace("weighted rest", "weighted rest + weighted rest"),
        FIXTURE.replace("weighted rest", "rest"),
        FIXTURE.replace("weighted rest", "zero"),
        FIXTURE.replace("elem ∷ rest", "elem ∷ elem"),
        FIXTURE.replace("weighted (elem", " weighted (elem"),
        FIXTURE.replace("weighted []", "weighted other"),
        FIXTURE + "\nweighted extra = 1\n",
        FIXTURE + "\nweighted-batch : ℕ\n",
        FIXTURE.replace("weighted rest", "weighted (rest)"),
        FIXTURE.replace("weighted rest", "1 + " * 130 + "weighted rest"),
    ):
        assert derive(mutant, "weighted", 4) is None, mutant

    with tempfile.TemporaryDirectory(prefix="folds-") as directory:
        root = Path(directory)
        project = root
        config = json.loads((TABLE / "antt-project.json").read_text())
        config["mounts"] = {key: str((TABLE / value).resolve())
                            for key, value in config["mounts"].items()}
        (project / "antt-project.json").write_text(json.dumps(config))
        src = project / "src"
        src.mkdir()
        (src / "Lib.antt").write_text("pub mod Bytes\npub mod WeightFold\n")
        bytes_path = src / "Bytes.antt"
        generated = derive((TABLE / "src" / "Bytes.antt").read_text(), "length", 16)
        assert generated is not None
        generated = derive(generated, "value-le", 8)
        assert generated is not None
        bytes_path.write_text(generated)

        weighted = derive(FIXTURE, "weighted", 2)
        assert weighted is not None
        fixture_path = src / "WeightFold.antt"
        fixture_path.write_text(weighted)
        elaboration = antt(project, root / "cache")
        if elaboration.returncode:
            raise RuntimeError(elaboration.stdout)
        laws = ["InstrTable.Bytes.length-batch-law",
                "InstrTable.Bytes.value-le-batch-law",
                "InstrTable.WeightFold.weighted-batch-law"]
        replay = antt_core(root / "cache", laws)
        if not audited(replay, len(laws)):
            raise RuntimeError(replay.stdout)
        for line in replay.stdout.splitlines():
            if line.startswith("-- it rests on ") or "passed" in line:
                print(line)

        wrong = weighted.replace(
            "2 * fold-generated-head-0", "7 * fold-generated-head-0", 1
        )
        assert wrong != weighted
        fixture_path.write_text(wrong)
        rejected = antt(project, root / "bad-cache")
        if rejected.returncode == 0 or "TypeMismatch" not in rejected.stdout:
            raise RuntimeError(rejected.stdout)
        print("Wrong batch rejected with TypeMismatch")
        print("Recognizer rejected 16 unsupported inputs")


if __name__ == "__main__":
    main()
