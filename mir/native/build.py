"""Reproduce the native example with the sibling Rattle bootstrap backend."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from certificate import certificate, check_word_list, partition, transparent_hints, unfoldings
from project import BOOT, MIR, options, prepare

LIMIT = "400000000000"


def check(folder, module, reject=None):
    cmd = ["antt", "check", "--step-limit", LIMIT, "-j", "3", f"src/{module}.antt"]
    result = subprocess.run(cmd, cwd=folder, capture_output=True, text=True)
    log = result.stdout + result.stderr
    if reject:
        if result.returncode != 1 or f"TypeMismatch: in `{reject}`" not in log:
            raise RuntimeError(f"Expected a failed equality at {reject}\n{log[-1800:]}")
    elif result.returncode:
        raise RuntimeError(log[:3000] + log[-500:])
    else:
        print(log.strip().splitlines()[-1].split(";")[0], flush=True)


def mutation(folder, image, offset):
    # Flip a bit at a surveyed code or static offset. Never run
    # the modified file. Require rejection by conversion in that piece.
    bad = bytearray(image)
    bad[offset] ^= 1
    pieces = partition(folder, bad)
    i = next(i for i, (a, b) in enumerate(zip(pieces, partition(folder, image))) if a != b)
    src = folder / "src"
    mod = src / "Mutation.antt"
    lib = src / "Lib.antt"
    saved = lib.read_text()
    mod.write_text("""from Build.Layout use value as hints
from Build.Statics use value as ids
from Build.Whole use value as source
from RattleMini.Program use piece
from Prim.Native.Nat use ℕ
from std.List use List, [], ◌∷◌
from std.Option use some
from std.Path use refl, ◌≡◌
""" + check_word_list(i, pieces[i], unfoldings()))
    lib.write_text(saved + "pub mod Mutation\n")
    try:
        check(folder, "Mutation", reject=f"check{i}")
    finally:
        mod.unlink()
        lib.write_text(saved)
    print(f"Rejected a flipped bit at file offset {offset} in piece {i}.", flush=True)


def build(folder, args):
    prepare(folder, args.packed)
    if args.packed:
        from packed import evaluator, correspondence_proof
        program, table = evaluator(folder)
    env = dict(os.environ, JOBS="2", BATCH="300", BATCH_BYTES="300000", ANTT="antt")
    subprocess.run(["bash", BOOT / "assemble.sh", "mixie"], cwd=folder, env=env, check=True)
    if (folder / "stubs").read_text().strip():
        raise ValueError("the backend inserted an overflow stub")
    binary = folder / "mixie"
    image = binary.read_bytes()
    pieces = partition(folder, image)
    src = folder / "src"
    transparent_hints(src)
    (src / "Checked.antt").write_text(certificate(pieces))
    shared = ("Clean", "Runs", "Exit")
    if args.packed:
        correspondence_proof(folder, program, table)
        modules = ("Trace", "Memory", "Execution", "Follow", "Wrapper", "Safety", "Loader",
                   "Launch", "EndToEnd", "Observed")
    else:
        modules = ("SourceProof", "Execution", "Safety", "Launch", "EndToEnd")
    with (src / "Lib.antt").open("a") as lib:
        lib.write("pub mod Checked\n")
        if args.packed:
            lib.write("pub mod Certificate\n")
        for name in (*shared, *modules):
            base = MIR / "native"
            if args.packed and name not in shared:
                base /= "packed"
            shutil.copy(base / f"{name}.antt", src)
            lib.write(f"pub mod {name}\n")
    check(folder, args.root)
    raw = subprocess.check_output(["antt", "nf", "--whole", "--step-limit", LIMIT,
                                   "src/Checked.antt", "image"], cwd=folder, text=True)
    fields = raw.strip().split(" ∷ ")
    if fields[-1] != "[]" or bytes(map(int, fields[:-1])) != image:
        raise ValueError("the normalized image differs from the ELF")
    entries = "\n".join(f.read_text() for f in folder.glob("Entries[0-9]*"))
    offsets = {int(i): int(off) for i, off in re.findall(
        r"\(function_item \(callee (\d+) C.no_args\)\) (\d+)", entries)}
    if set(offsets) != set(range(7 if args.packed else 2)):
        raise ValueError(f"unexpected function survey: {offsets}")
    mutation(folder, image, offsets[1])
    if args.packed:
        arena = int(re.search(r"\(static_item 0\) (\d+)", entries)[1])
        mutation(folder, image, arena + 12 * 8)
    if binary.read_bytes() != image:
        raise ValueError("the executable changed during checking")
    status = subprocess.run([binary], cwd=folder, timeout=15).returncode
    expected = 11 if args.packed else 42
    if status != expected:
        raise ValueError(f"expected exit {expected}, got {status}")
    example = "packed evaluator (16 words, root 15)" if args.packed else "19 + 23"
    report = (f"{len(pieces)} proved pieces, {len(image)} matching bytes, no stubs\n"
              f"Linux x86-64 exit {status} for {example}\n")
    print(report, end="")
    (folder / "report.txt").write_text(report)


def main():
    args = options()
    dest = args.dest
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "report.txt").unlink(missing_ok=True)
    subprocess.run(["bash", BOOT / "mounts/generate.sh"], check=True)
    # assemble.sh removes files in its working directory. Always give it
    # a new one, then retain the project so the proof can be reopened.
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        folder = Path(tmp)
        build(folder, args)
        shutil.copytree(folder / "src", dest / "src", dirs_exist_ok=True)
        for name in ("antt-project.json", "mixie", "report.txt"):
            (folder / name).replace(dest / name)


if __name__ == "__main__":
    main()
