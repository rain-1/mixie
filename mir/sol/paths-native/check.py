"""Reify and test the RattleMini executable for a production Paths export."""

import argparse
import hashlib
import json
from math import comb
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

MIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(MIR / "native"))

from build import LIMIT, check, mutation
from certificate import certificate, partition, transparent_hints
from project import BOOT, RATTLE, prepare
from recheck import recheck
from counts import counts
from launch import install

POINTS = ((0, 0), (0, 40), (40, 0), (1, 1), (2, 3), (20, 20))

HEADER = """from Mixer.Emit use ctx
from Mixer.Words use make, imm
from RattleLanguage.Syntax use Function, Statement, Ty, add, assign, binary, block,
    cond, constant, copy, eq, exit, function, int, loop, lt, mul, ne, operand,
    raw_pointer, return, seq, skip, sub, u8, u64, wrapping
from RattleMini.Source use Source
from native.List use get_elem?
from std.List use List, [], ◌∷◌
from std.Option use none
"""

IDENTITY = """from Build.Whole use table
from Mixer.DPGrid use table as grid
from std.Bool use false
from std.Path use refl, ◌≡◌

pub exact : table ≡ grid false
exact = refl
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def wrapper(export):
    # Compare the complete u64 result before returning a single status byte.
    body = "seq (return (constant (int u8) 0)) skip"
    for index, (x, y) in reversed(list(enumerate(POINTS, 1))):
        body = (
            f"seq (Statement.call 0 (function 1 []) "
            f"[ constant raw_pointer 0, imm {x}, imm {y} ])\n"
            f"  (seq (assign 1 (binary eq (int u64) (copy 0) (imm {comb(x+y, x)})))\n"
            f"    (seq (cond (copy 1) skip "
            f"(seq (return (constant (int u8) {index})) skip))\n"
            f"      ({body})))"
        )
    return HEADER + f"""
abbrev pub table : List Function
table = {export}

abbrev pub main : Function
main = record {{
  generics = record {{ parameter_count = 0; terms = [] }};
  parameters = [];
  variables = [ int u64, Ty.bool ];
  result = int u8;
  body = {body}
}}

abbrev pub value : Source
value = record {{
  declarations = ctx.declarations;
  functions = get_elem? (main ∷ table);
  statics = λ _. none;
  main = 0
}}
"""


CLAIMS = ("Build.Identity.exact", "Build.Execution.executes", "Build.Wrapper.initial",
          "Build.Checked.executable", "Build.Launch.safe", "Build.Runs.safe_launch",
          "Build.Runs.runs", "Build.Exit.normal_exit")


def prove_launch(folder):
    src = folder / "src"
    (src / "Counts.antt").write_text(counts(POINTS), encoding="utf-8")
    with (src / "Lib.antt").open("a", encoding="utf-8") as lib:
        lib.write("pub mod Counts\n")
        for name in ("ScalarRules", "KernelRow", "Execution", "Wrapper"):
            shutil.copyfile(Path(__file__).with_name(name + ".antt"), src / (name + ".antt"))
            lib.write(f"pub mod {name}\n")
    install(src)
    check(folder, "Exit")


def build(folder, export):
    prepare(folder, False)
    src = folder / "src"
    (src / "Whole.antt").write_text(wrapper(export), encoding="utf-8")
    (src / "Identity.antt").write_text(IDENTITY, encoding="utf-8")
    with (src / "Lib.antt").open("a", encoding="utf-8") as lib:
        lib.write("pub mod Identity\n")
    check(folder, "Identity")
    whole = src / "Whole.antt"
    original = whole.read_text(encoding="utf-8")
    mutated = original.replace("binary (add wrapping)", "binary (mul wrapping)", 1)
    if mutated == original:
        raise ValueError("the loaded MIR has no recurrence addition to mutate")
    whole.write_text(mutated, encoding="utf-8")
    try:
        check(folder, "Identity", reject="exact")
    finally:
        whole.write_text(original, encoding="utf-8")
    print("Rejected the MIR table with a changed recurrence.", flush=True)
    env = dict(os.environ, JOBS="2", BATCH="300", BATCH_BYTES="300000", ANTT="antt")
    subprocess.run(["bash", BOOT / "assemble.sh", "paths"], cwd=folder, env=env, check=True)
    if (folder / "stubs").read_text().strip():
        raise ValueError("the backend inserted an overflow stub")

    binary = folder / "paths"
    image = binary.read_bytes()
    pieces = partition(folder, image)
    transparent_hints(src)
    (src / "Checked.antt").write_text(certificate(pieces), encoding="utf-8")
    with (src / "Lib.antt").open("a", encoding="utf-8") as lib:
        lib.write("pub mod Checked\n")
    check(folder, "Checked")
    prove_launch(folder)
    raw = subprocess.check_output(
        ["antt", "nf", "--whole", "--step-limit", LIMIT, "src/Checked.antt", "image"],
        cwd=folder, text=True,
    )
    fields = raw.strip().split(" ∷ ")
    if fields[-1] != "[]" or bytes(map(int, fields[:-1])) != image:
        raise ValueError("the normalized image differs from the ELF")
    entries = "\n".join(f.read_text() for f in folder.glob("Entries[0-9]*"))
    offsets = {int(i): int(off) for i, off in re.findall(
        r"\(function_item \(callee (\d+) C.no_args\)\) (\d+)", entries)}
    if set(offsets) != {0, 1}:
        raise ValueError(f"unexpected function survey: {offsets}")
    mutation(folder, image, offsets[1])
    if binary.read_bytes() != image:
        raise ValueError("the executable changed during checking")
    status = subprocess.run([binary], cwd=folder, timeout=15).returncode
    if status != 0:
        raise ValueError(f"ELF failed the Paths comparison, exit status {status}")
    return image, pieces, offsets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path, help="optimized.mir from the production Paths run")
    parser.add_argument("--model", type=Path, help="optional executable x86-run from Rattle")
    parser.add_argument("--recheck", action="store_true",
                        help="replay the table identity and ELF certificate with both kernels")
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("this test needs x86-64 Linux")
    expected = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
    revision = subprocess.check_output(["git", "-C", RATTLE, "rev-parse", "HEAD"], text=True).strip()
    if revision != expected:
        raise ValueError(f"Rattle must be at {expected}, found {revision}")
    source = args.export.read_bytes()
    upstream = json.loads((args.export.parent / "report.json").read_text())
    if upstream["status"] != "passed" or upstream["sha256"]["optimized.mir"] != digest(source):
        raise ValueError("the export does not match the production report")
    if not shutil.which("antt"):
        raise ValueError("the pinned antt must be on PATH")
    root = MIR.parent / "out" / "sol" / "paths-native"
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="run-", dir=root))
    temporary = folder / "tmp"
    temporary.mkdir()
    os.environ["TMPDIR"] = str(temporary)
    print(f"Run directory {folder}", flush=True)
    (folder / "optimized.mir").write_bytes(source)
    image, pieces, offsets = build(folder, source.decode("utf-8"))
    if args.recheck:
        recheck(folder, "Exit", CLAIMS)
    if (folder / "paths").read_bytes() != image:
        raise ValueError("the checked executable changed before replay")
    model_status = None
    if args.model is not None:
        model_status = subprocess.run(
            [args.model.resolve(), folder / "paths"], cwd=folder, timeout=120
        ).returncode
        if model_status != 0:
            raise ValueError(f"x86-run failed the Paths comparison, exit status {model_status}")
    report = {
        "status": "passed",
        "rattle_revision": revision,
        "mir_sha256": digest(source),
        "elf_sha256": digest(image),
        "elf_bytes": len(image),
        "computed_pieces": len(pieces),
        "complete_mir_table_matches_grid": True,
        "changed_mir_table_rejected": True,
        "kernel_byte_mutation_rejected_at": offsets[1],
        "overflow_stubs": 0,
        "observed_points": [[x, y, comb(x+y, x)] for x, y in POINTS],
        "dual_kernel_replay": args.recheck,
        "axiom_free_claims": list(CLAIMS) if args.recheck else [],
        "linux_exit": 0,
        "modeled_exit": model_status,
    }
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f"Paths native check failed: {error}")
