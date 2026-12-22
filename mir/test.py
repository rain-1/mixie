"""Regression tests for the executable witnesses. Verification is in the AnTT files."""
import itertools
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def normal(module, name):
    result = subprocess.run(
        ["antt", "nf", f"src/{module}.antt", name], text=True, capture_output=True
    )
    if result.returncode:
        raise RuntimeError(result.stderr[:2000])
    return result.stdout.strip().replace("RattleLanguage.Syntax.", "")


def negative(module, good, wrong, declaration, *, entry=None):
    # Keep the deliberately invalid module outside the checked source tree.
    source = Path(f"src/{module}.antt").read_text()
    assert source.count(good) == 1
    with tempfile.TemporaryDirectory(dir=".") as scratch:
        project = json.loads(Path("antt-project.json").read_text())
        project["mounts"] = {k: str(Path(v).resolve()) for k, v in project["mounts"].items()}
        (Path(scratch) / "antt-project.json").write_text(json.dumps(project))
        path = shutil.copytree("src", Path(scratch) / "src") / f"{module}.antt"
        path.write_text(source.replace(good, wrong))
        if entry is not None:
            path = path.with_name(f"{entry}.antt")
        result = subprocess.run(["antt", "check", path], text=True, capture_output=True)
        log = result.stderr + result.stdout
        if result.returncode != 1 or "TypeMismatch" not in log or declaration not in log:
            raise RuntimeError(f"Expected refusal of wrong branch, got {log[:500]}")


def main():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled.")
    original = normal("Demo", "original")
    direct = normal("Demo", "direct")
    assert original.count("cond ") == 3 and "copy 1" in original
    assert direct == ("seq (cond (copy 0) (seq (return (constant bool 0)) skip) "
                      "(seq (return (constant bool 1)) skip)) skip")
    assert normal("Demo", "compiler-result") == "(true, false)"
    assert normal("Demo", "generator-component").count("cond ") == 15
    assert normal("Demo", "generated-high") == normal("Demo", "high")
    assert normal("Demo", "self-high") == normal("Demo", "high")
    assert normal("Demo", "final-body") == direct
    assert normal("Demo", "answer") == "false"
    print("All three projections produced the expected MIR and result.")

    # Code is indexed by (dynamic, static), the sweep by (static, dynamic).
    observed = re.findall(r"true|false", normal("Demo", "sweep"))
    expected = [p[2*x + a] for p in itertools.product(("false", "true"), repeat=4)
                for a, x in itertools.product(range(2), repeat=2)]
    assert observed == expected
    assert re.findall(r"true|false", normal("Demo", "self-sweep")) == expected
    print("All 16 programs passed on all 4 inputs via self-application and the generator.")

    invert = normal("Examples", "invert")
    assert "parameters = bool ∷ []; result = bool; variables = [];" in invert
    assert invert.endswith("body = " + direct + "}")
    assert normal("Examples", "reject") == "none"
    opcode = normal("Interpreter", "exclusive-or")
    assert opcode.startswith("some record") and opcode.count("cond ") == 3
    assert re.findall(r"copy (\d+)", opcode) == ["0", "1", "1"]
    assert re.findall(r"constant bool (\d+)", opcode) == ["0", "1", "1", "0"]
    print("Hand-written MIR passed the negation, opcode 0110 and fault tests.")
    negative("Examples", "fault.body ≡ literal true", "fault.body ≡ literal false", "pruned")
    print("AnTT refused the deliberately incorrect branch proof.")


if __name__ == "__main__":
    main()
