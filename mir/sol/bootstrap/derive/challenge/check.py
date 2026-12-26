"""Replay the frozen challenge on the configured AnTT toolchain."""
from itertools import combinations
import json
import re
from math import prod
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "instrtable"))
from common import HERE as TABLE, antt, antt_core, audited

IMPORTS = """from Prim.Native.Nat use ℕ, zero, suc, ◌+◌, ◌*◌
from std.List use List, [], ◌∷◌
from std.Path use ◌≡◌, refl, ap

"""
VALUES = [2, 0, 1, 1, 0, 1, 1, 1, 1]


def oracle(values, include_empty):
    start = 0 if include_empty else 1
    return sum(prod(subset) for size in range(start, len(values) + 1)
               for subset in combinations(values, size))


def generate(path, name, width, supported):
    result = subprocess.run(
        [sys.executable, str(HERE.parent / "folds/generate.py"), str(path),
         name, str(width)], capture_output=True, check=True,
    )
    status = result.stderr.decode().strip() or "generated"
    print(f"Generation {name} width {width}: {status}")
    if supported:
        assert not result.stderr and result.stdout != path.read_bytes()
    else:
        assert result.stderr and result.stdout == path.read_bytes()
    return result.stdout.decode()


def replay(root, cache, labels, claims=()):
    result = antt(root, root / cache)
    print(f"Elaboration {labels}: exit {result.returncode}")
    assert result.returncode == 0, result.stdout
    result = antt_core(root / cache, claims)
    print(f"Replay {labels}: exit {result.returncode}")
    assert audited(result, len(claims)), result.stdout
    for line in result.stdout.splitlines():
        if line.startswith("-- it rests on ") or "passed" in line:
            print(line)


def kernel_control(path, root):
    """Alter only the implementation in the elaborated core, keeping the proof fixed."""
    printed = subprocess.run(
        ["antt", "print", "--standalone", path, "subsequence-weight-batch-law"],
        check=True, text=True, capture_output=True,
    ).stdout
    # The stock kernels already supply native Nat, its operations and Prim.Unit.
    prelude, start, body = printed.partition('data "std.List.Defs.List"')
    if not start or any("Prim.Native.Nat." not in line for line in prelude.splitlines() if line):
        raise ValueError("unexpected primitive prelude")
    core = re.sub(r'^record "Prim\.Unit" [^\n]*\n', "", start + body, flags=re.MULTILINE)
    good = root / "good.core.antt"
    good.write_text(core)
    command = ["antt-core", "--allow-native-ext", "nat", "-j", "1", "--kernel"]
    subprocess.run([*command, "both", good], capture_output=True, check=True)
    lines = core.splitlines(keepends=True)
    index, = (i for i, line in enumerate(lines)
              if line.startswith('"InstrTable.Challenge.subsequence-weight-batch.@0" = '))
    old, new = (rf"(\nat {n}) fold-generated-head-0" for n in (1, 2))
    if lines[index].count(old) != 1:
        raise ValueError("unexpected coefficient")
    lines[index] = lines[index].replace(old, new)
    bad = root / "changed.core.antt"
    bad.write_text("".join(lines))
    for kernel in ("new", "proved"):
        run = subprocess.run([*command, kernel, bad], capture_output=True, text=True)
        detail = run.stdout + run.stderr
        if (run.returncode != 1 or "subsequence-weight-batch-law.@0" not in detail
                or "TypeMismatch" not in detail):
            raise ValueError(detail)
        print(f"PASS {kernel} rejected the changed coefficient at the unchanged core law")


def main():
    with tempfile.TemporaryDirectory(prefix="fold-challenge-") as directory:
        root = Path(directory)
        config = json.loads((TABLE / "antt-project.json").read_text())
        config["mounts"] = {key: str((TABLE / value).resolve())
                            for key, value in config["mounts"].items()}
        (root / "antt-project.json").write_text(json.dumps(config))
        src = root / "src"
        src.mkdir()
        (src / "Lib.antt").write_text("pub mod Challenge\n")
        path = src / "Challenge.antt"
        path.write_text(IMPORTS + (HERE / "unsupported.antt").read_text())
        replay(root, "unsupported-cache", "valid unsupported source")
        generate(path, "double-count", 3, supported=False)
        original = IMPORTS + (HERE / "supported.antt").read_text()
        path.write_text(original)
        replay(root, "source-cache", "supported source")
        first = generate(path, "subsequence-weight", 3, supported=True)
        path.write_text(first)
        generated = generate(path, "subset-mass", 4, supported=True)
        claims = []
        checks = []
        for name, width, include_empty in (
            ("subsequence-weight", 3, True), ("subset-mass", 4, False),
        ):
            claims.append(f"InstrTable.Challenge.{name}-batch-law")
            for length in (0, 1, width - 1, width, width + 1, 2 * width, 2 * width + 1):
                values = VALUES[:length]
                expected = oracle(values, include_empty)
                literal = " ∷ ".join([*map(str, values), "[]"])
                print(f"Oracle {name} length {length}: {expected}")
                for function in (name, f"{name}-batch"):
                    claim = f"{function}-example-{length}"
                    checks.append(f"pub {claim} : {function} ({literal}) ≡ {expected}\n{claim} = refl")
                    claims.append(f"InstrTable.Challenge.{claim}")
        path.write_text(generated + "\n" + "\n\n".join(checks) + "\n")
        replay(root, "batch-cache", "laws and concrete examples", claims)
        kernel_control(path, root)
        wrong = first.replace("1 + fold-generated-head-0", "2 + fold-generated-head-0", 1)
        assert wrong != first
        path.write_text(wrong)
        rejected = antt(root, root / "wrong-cache")
        print(f"Elaboration corrupted residual and unchanged law: exit {rejected.returncode}")
        print(rejected.stdout)
        assert rejected.returncode == 1 and "TypeMismatch" in rejected.stdout


if __name__ == "__main__":
    main()
