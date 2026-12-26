"""Check the generated value-le answers against the parser's AnTT declaration."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

OUT = Path("out/mini-antt")
BYTES = Path("mir/sol/bootstrap/instrtable/src/Bytes.antt")
STDLIB = Path("../rattle/antt/lib")
IMPORTS = """from InstrTable.Bytes use value-le
from std.List use [], ◌∷◌
from std.Path use refl, ◌≡◌
"""


def command(cache, *args, status=0):
    run = subprocess.run(
        args, text=True, capture_output=True, timeout=180,
        env=dict(os.environ, ANTT_CACHE_DIR=str(cache.resolve())),
    )
    if run.returncode != status:
        raise RuntimeError(f"{args[0]} returned {run.returncode}\n{run.stdout}{run.stderr}")
    return run


def equation(name, answer, values):
    items = " ∷ ".join([*(str(b) for b in values), "[]"])
    return f"\npub {name} : value-le ({items}) ≡ {answer}\n{name} = refl\n"


def check(work):
    # Mount the original source through a symlink, without reusing the larger
    # parser project's build configuration or replacing its declaration.
    instrtable = work / "instrtable" / "src"
    instrtable.mkdir(parents=True)
    (instrtable / "Lib.antt").write_text("pub mod Bytes\n")
    (instrtable / "Bytes.antt").symlink_to(os.path.relpath(BYTES, instrtable))
    (instrtable.parent / "antt-project.json").write_text(json.dumps({
        "name": "InstrTable",
        "mounts": {"std": os.path.relpath(STDLIB, instrtable.parent),
                   "native": os.path.relpath(STDLIB / "native", instrtable.parent)},
        "native-extensions": ["nat"],
    }))
    (work / "antt-project.json").write_text(json.dumps({
        "name": "ValueLE",
        "mounts": {"InstrTable": "instrtable", "std": os.path.relpath(STDLIB, work),
                   "native": os.path.relpath(STDLIB / "native", work)},
        "native-extensions": ["nat"],
    }))
    source = work / "src" / "Lib.antt"
    source.parent.mkdir()
    rows = [line.split("\t") for line in (OUT / "value-le.tsv").read_text().splitlines()]
    names = [f"answer-{row[0]}" for row in rows]
    if len(names) != 9 or len(set(names)) != 9:
        raise ValueError("expected nine distinct cases")
    source.write_text(IMPORTS + "".join(
        equation(name, int(answer), list(map(int, values)))
        for name, (_, answer, *values) in zip(names, rows)
    ))
    cache = work / "cache"
    command(cache, "antt", "check", "-j", "1", source.parent)
    show = [flag for name in names for flag in ("--show", f"ValueLE.{name}")]
    audit = command(cache, "antt-core", "--kernel", "both", "--allow-native-ext",
                    "nat", "-j", "1", *show, cache).stdout
    deps = [line for line in audit.splitlines() if line.startswith("-- it rests on ")]
    if not (audit.rstrip().endswith("passed") and len(deps) == len(names)
            and all(line.endswith("; axioms: none") for line in deps)):
        raise ValueError(f"incomplete audit\n{audit}")
    (OUT / "value-le-audit.txt").write_text(audit)

    _, answer, *values = next(row for row in rows if row[0] == "low-first")
    source.write_text(IMPORTS + equation("wrong-result", int(answer) + 1, list(map(int, values))))
    rejected = command(cache, "antt", "check", "--no-cache", "-j", "1", source, status=1)
    diagnostic = rejected.stderr + rejected.stdout
    mismatch = (f"TypeMismatch: in `wrong-result`: computed as far as they go, "
                f"the two types are `Path ℕ {answer} {int(answer) + 1}` (expected) "
                f"and `Path ℕ {answer} {answer}` (found)")
    if mismatch not in diagnostic:
        raise ValueError(f"wrong-result failed unexpectedly\n{diagnostic}")
    print("PASS 9 imported value-le equations with both AnTT kernels, no axioms")
    print("PASS wrong-result rejected with the expected path endpoint mismatch")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        check(Path(directory))
