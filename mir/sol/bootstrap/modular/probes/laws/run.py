"""Audit direct Take and Offsets and reject semantic changes in either."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("bootstrap", type=Path)
cli.add_argument("work", type=Path)
cli.add_argument("--width", type=int, choices=(8, 16), default=16)
args = cli.parse_args()
bootstrap = args.bootstrap.resolve()
work = args.work.resolve()
work.mkdir()
sys.path[:0] = [str(bootstrap / item) for item in ("derive", "reuse")]
from definitions import TABLE, command, project, require
from offsets import generate as offsets
from parser_batch import generate as take


def emit(**observation):
    print(json.dumps(observation, ensure_ascii=False), flush=True)


def setup(name, modules):
    directory = work / name
    project(directory, "InstrTable")
    src = directory / "src"
    shutil.copytree(TABLE / "src", src, dirs_exist_ok=True)
    lib = src / "Lib.antt"
    lib.write_text(lib.read_text() + "\n" + "".join(f"pub mod {stem}\n" for stem in modules))
    for stem, source in modules.items():
        (src / f"{stem}.antt").write_text(source)
    return src, directory / "cache"


def mutate(source, law, old, new):
    before, marker, after = source.partition(f"pub {law} :")
    require(marker and before.count(old) == 1, f"mutation did not uniquely target {law}")
    return before.replace(old, new) + marker + after


probe = work / "unused"
sources = {"FastTake": take(probe, TABLE, args.width, direct=True),
           "FastOffsets": offsets(probe, TABLE, direct=True)}
require(not probe.exists(), "direct generator created a normalization probe")
emit(sources={stem: hashlib.sha256(source.encode()).hexdigest() for stem, source in sources.items()})
claims = ["FastTake.batch-law", "FastTake.region-law",
          "FastOffsets.walk-law", "FastOffsets.full-blocks-law"]
src, cache = setup("generated", sources)
command("antt", "check", "-j", "1", src, cache=cache)
emit(case="generated", elaboration_status=0)
for kernel in ("new", "proved"):
    flags = [flag for claim in claims for flag in ("--show", "InstrTable." + claim)]
    replay = command("antt-core", "--kernel", kernel, "--allow-native-ext", "nat",
                     "-j", "1", *flags, cache)
    output = replay.stdout.replace(str(cache), "CACHE").splitlines()
    axioms = [line for line in output if line.startswith("-- it rests on ")]
    require(len(axioms) == len(claims) and all(line.endswith("; axioms: none") for line in axioms)
            and output[-1].endswith("passed"), f"incomplete replay for {kernel}")
    emit(case="generated", kernel=kernel, status=replay.returncode,
         verdict=output[-1], obligations=dict(zip(claims, axioms)))

for stem, law, old, new in (
    ("FastTake", "batch-law", "(batch n (p + 1", "(batch n (p + 0"),
    ("FastOffsets", "walk-law", "a = mix l.a ", "a = mix l.b "),
):
    changed = mutate(sources[stem], law, old, new)
    src, cache = setup("wrong-" + stem, {**sources, stem: changed})
    check = command("antt", "check", "-j", "1", src, cache=cache, status=1)
    diagnostics = (check.stdout + check.stderr).replace(str(work), "WORK")
    rows = [line.strip() for line in diagnostics.splitlines()
            if "TypeMismatch" in line or law in line]
    require(any(f"TypeMismatch: in `{law}`" in line for line in rows),
            f"wrong rejection: {diagnostics}")
    emit(case=stem, status=check.returncode, changed=[old, new], diagnostics=rows)
