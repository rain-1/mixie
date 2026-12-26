"""Reproduce the independent ABI commit specialization experiment."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ABI = HERE.parents[1] / "abi/src/Lib.antt"
LIB = Path(os.environ.get("ANTT_LIB", HERE.parents[5] / "rattle/rattle/antt/lib")).resolve()
WORK = Path(sys.argv[1]).resolve()
WORK.mkdir()
KERNELS = ("new", "proved")


def sample(args, directory, expected=0):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic_ns()
    run = subprocess.run(
        ["taskset", "-c", "0", "/usr/bin/time", "-f", "peak %M", *args],
        cwd=directory, env={**os.environ, "ANTT_CACHE_DIR": str(directory / "cache")},
        capture_output=True, text=True,
    )
    end = resource.getrusage(resource.RUSAGE_CHILDREN)
    if run.returncode != expected:
        raise RuntimeError(run.stdout + run.stderr)
    return {
        "cpu_ns": round((end.ru_utime + end.ru_stime - before.ru_utime - before.ru_stime) * 1e9),
        "wall_ns": time.monotonic_ns() - start,
        "rss_kib": int(run.stderr.strip().splitlines()[-1].split()[1]),
        "stdout": run.stdout,
        "stderr": "\n".join(run.stderr.strip().splitlines()[:-1]),
    }


def setup(name, source=None, client=None):
    directory = WORK / name
    src = directory / "src"
    src.mkdir(parents=True)
    (directory / "antt-project.json").write_text(json.dumps({
        "name": "Independent",
        "mounts": {"std": str(LIB), "native": str(LIB / "native")},
        "native-extensions": ["nat"],
    }))
    original = ABI.read_text()
    for symbol in ("Memory", "store", "commit"):
        old = f"abbrev {symbol} :"
        assert original.count(old) == 1
        original = original.replace(old, f"abbrev pub {symbol} :")
    header = ("pub mod Batch\n" if source else "") + ("pub mod Client\n" if client else "")
    (src / "Lib.antt").write_text(header + original)
    if source:
        (src / "Batch.antt").write_text(source)
    if client:
        (src / "Client.antt").write_text(client)
    return directory


def obligations(operation, length, wrong=False):
    imported = "Independent" if operation == "commit" else "Independent.Batch"
    source = f"""from {imported} use {operation}
from Prim.Native.Nat use ℕ
from std.List use List, [], ◌∷◌
from std.Path use refl, ◌≡◌

abbrev values : List ℕ
values = {" ∷ ".join([*(str(17 + 3*i) for i in range(length)), "[]"])}

abbrev result : ℕ → ℕ
result = {operation} (λ j. 7) 20 values
"""
    for k, index in enumerate([19, *range(20, 20 + length), 20 + length]):
        expected = 17 + 3*(index - 20) if 20 <= index < 20 + length else 7
        expected += int(wrong and k == 1)
        source += f"\npub point{k} : result {index} ≡ {expected}\npoint{k} = refl\n"
    return source


def replay(directory, kernel, *extra):
    result = sample(["antt-core", "--kernel", kernel, "--allow-native-ext", "nat", "-j", "1", *extra, "cache"],
                    directory)
    assert result["stdout"].rstrip().endswith("passed"), result
    return result


batch = (HERE / "Batch.antt").read_text()
check = ["antt", "check", "-j", "1", "src"]
law = setup("law", batch)
print(json.dumps({"setup": "law", "observation": sample(check, law)}), flush=True)
for kernel in KERNELS:
    result = replay(law, kernel, "--show", "Independent.Batch.batch-law")
    report = result["stdout"].splitlines()
    assert report[-2].endswith("axioms: none"), report[-2:]
    result["stdout"] = "\n".join([*report[:5], *report[-3:]])
    print(json.dumps({"audit": "law", "kernel": kernel, "observation": result}), flush=True)

mutation = batch.replace("(advance i + 1) xs\n\npub", "(advance i) xs\n\npub")
assert mutation != batch
for name, directory in [
    ("wrong-stride", setup("wrong-stride", mutation)),
    ("wrong-value", setup("wrong-value", batch, obligations("batch", 5, True))),
]:
    result = sample(check, directory, expected=1)
    assert "TypeMismatch" in result["stdout"], result
    print(json.dumps({"control": name, "observation": result}), flush=True)

for length in (24, 96):
    dirs = {
        "stock": setup(f"stock-{length}", client=obligations("commit", length)),
        "batch": setup(f"batch-{length}", batch, obligations("batch", length)),
    }
    for variant, directory in dirs.items():
        print(json.dumps({"setup": variant, "length": length, "observation": sample(check, directory)}), flush=True)
    for kernel in KERNELS:
        for index in range(6):
            order = ["a", "batch", "aa"][::1 if index < 3 else -1]
            shift = index % 3
            order = order[shift:] + order[:shift]
            row = {tag: replay(dirs["batch" if tag == "batch" else "stock"], kernel) for tag in order}
            print(json.dumps({"kernel": kernel, "length": length, "round": index, "order": order, "samples": row}), flush=True)
