"""Check two generated list programs and the stock byte reader with both kernels."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

OUT = Path("out/mini-antt")
BYTES = Path("mir/sol/bootstrap/instrtable/src/Bytes.antt")
STDLIB = Path(os.environ.get("MINI_ANTT_ROOT", "../rattle/antt")) / "lib"
IMPORTS = "from InstrTable.Bytes use value-le\n"
DECODE_LAW = """
pub decoded-agrees : (xs : List ℕ) → decoded xs ≡ value-le xs
decoded-agrees [] = refl
decoded-agrees (b ∷ bs) = ap (λ a. b + 256 * a) (decoded-agrees bs)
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
    prelude = IMPORTS + Path("mini-antt/ListLaws.antt").read_text()
    fusion = (OUT / "fusion.antt").read_text()
    decoded = (OUT / "value-le.antt").read_text()
    source.write_text(prelude + fusion + decoded + DECODE_LAW + "".join(
        equation(name, int(answer), list(map(int, values)))
        for name, (_, answer, *values) in zip(names, rows)
    ))
    (OUT / "list-checks.antt").write_text(source.read_text())
    names.extend(["fold-map", "same", "decoded-agrees"])
    cache = work / "cache"
    command(cache, "antt", "check", "-j", "1", source.parent)
    show = [flag for name in names for flag in ("--show", f"ValueLE.{name}")]
    audit = command(cache, "antt-core", "--kernel", "both", "--allow-native-ext",
                    "nat", "-j", "1", *show, cache).stdout
    lines = audit.splitlines()
    audited = [lines[i-1].split('"')[1] for i, line in enumerate(lines)
               if line.startswith("-- it rests on ") and line.endswith("; axioms: none")]
    if not (audit.rstrip().endswith("passed") and "kernel: new" in audit
            and "kernel: proved" in audit and sorted(audited) == sorted(f"ValueLE.{n}" for n in names)):
        raise ValueError(f"incomplete list audit, got {audited}")
    (OUT / "value-le-audit.txt").write_text(audit)

    _, answer, *values = next(row for row in rows if row[0] == "low-first")
    source.write_text(prelude + equation("wrong-result", int(answer) + 1, list(map(int, values))))
    rejected = command(cache, "antt", "check", "--no-cache", "-j", "1", source, status=1)
    diagnostic = rejected.stderr + rejected.stdout
    mismatch = (f"TypeMismatch: in `wrong-result`: computed as far as they go, "
                f"the two types are `Path ℕ {answer} {int(answer) + 1}` (expected) "
                f"and `Path ℕ {answer} {answer}` (found)")
    if mismatch not in diagnostic:
        raise ValueError(f"wrong-result failed unexpectedly\n{diagnostic}")
    print("PASS 9 imported value-le equations with both AnTT kernels, no axioms")
    print("PASS wrong-result rejected with the expected path endpoint mismatch")
    print("PASS generic fold-map, emitted fusion example and byte-reader law for all lists")

    before, after = fusion.split("\nafter = ")
    if after.count("foldL 4 ") != 1:
        raise ValueError("unexpected fused base")
    source.write_text(prelude + before + "\nafter = " + after.replace("foldL 4 ", "foldL 5 "))
    rejected = command(cache, "antt", "check", "--no-cache", "-j", "1", source, status=1)
    if "TypeMismatch: in `same`" not in rejected.stderr + rejected.stdout:
        raise ValueError(f"unexpected fusion diagnostic\n{rejected.stderr}{rejected.stdout}")
    print("PASS wrong fused base rejected in the all-lists theorem")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        check(Path(directory))
