"""Run the original ten workloads through the production Rattle frontend."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RATTLE = ROOT.parent / "rattle"
sys.path.insert(0, str(ROOT / "mir/mvp"))
from ten import CASES, Grid, original
from work import work_counts

SOURCES = {name: HERE / (name + ".rt") for name in CASES if name != "bandwidth-blocks"}
for pilot in ("paths", "nonadjacent"):
    SOURCES[pilot] = HERE.parent / (pilot + "-source") / (pilot + ".rt")


def digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(*args):
    subprocess.run(args, check=True, timeout=120)


def harness(name, case, expected):
    source = SOURCES[name].read_text()
    if name == "paths":
        # Replace only the closed source verdict's example entry point.
        source, sep, _ = source.partition("#[total]\nfn main()")
        if not sep:
            raise ValueError("Paths main changed")
    args = ", ".join(map(str, case.shared))
    if not isinstance(case, Grid):
        args = f"&[{args}]"
    call = f"{name.replace('-', '_')}({args})"
    return source + f"\nfn main() -> u8 {{ if {call} == {expected}u64 {{ 0 }} else {{ 1 }} }}\n"


def check(name, expected, work, compiler, core):
    case = CASES[name]
    if expected != case.answer:
        raise ValueError(f"{name} Scheme gave {expected}, expected {case.answer}")
    crate = name.replace("-", "_")
    src = work / f"{name}.rt"
    src.write_text(harness(name, case, expected))
    mir = src.with_suffix(".mir")
    result = src.with_suffix(".result")
    exe = src.with_suffix(".elf")
    opts = ["--crate-name", crate, "--output"]
    run(compiler, "mir", *opts, mir, "--interface", work / "core.rti",
        "--codegen-interface", work / "core.rtc", src)
    run(compiler, "interpret", *opts, result, work / "core.mir", mir)
    if result.read_text().strip() != "returned 0":
        raise ValueError(f"{name} MIR failed: {result.read_text()}")
    run(compiler, "build", "--unproved", "--library-crates", "core", *opts, exe,
        f"core={core}", f"{crate}={src},core")
    times = []
    for _ in range(5):
        start = perf_counter_ns()
        subprocess.run([exe], check=True, timeout=30, capture_output=True)
        times.append(perf_counter_ns() - start)
    print(f"{name} = {expected} (Scheme, MIR, native)", flush=True)
    return dict(name=name, inputs=case.shared, scheme=expected, source_sha256=digest(SOURCES[name]),
                harness_sha256=digest(src), mir_sha256=digest(mir), elf_sha256=digest(exe),
                work=work_counts(name, case.shared), mir_exit=0, native_exit=0, median_process_ns=median(times),
                harness_proof="unproved", mixer_admission="not attempted")


def compiler_path():
    local = ROOT / ".tools/rattle"
    default = local if local.is_file() else RATTLE / "rattle/build/rattle"
    return Path(os.environ.get("RATTLE_BIN", default)).resolve()


def prepare_core(work, compiler):
    core = RATTLE / "rattle/library/core/src/lib.rt"
    opts = ["--crate-name", "core", "--library-crates", "core", "--output"]
    run(compiler, "interface", *opts, work / "core.rti", "--codegen-output", work / "core.rtc", core)
    run(compiler, "mir", *opts, work / "core.mir", core)
    return core


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=SOURCES)
    args = parser.parse_args()
    names = [args.case] if args.case else list(SOURCES)
    compiler = compiler_path()
    pin = subprocess.check_output(["git", "-C", RATTLE, "rev-parse", "HEAD"], text=True).strip()
    if pin != "3237c1496bb7566637d2bacf51c67d8c984d4e56":
        raise ValueError(f"unexpected Rattle revision {pin}")
    run("git", "-C", RATTLE, "diff", "--quiet", "HEAD", "--", "rattle/library/core")
    out = ROOT / "out/sol/ports"
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=out))
    print(work, flush=True)
    core = prepare_core(work, compiler)
    answers = original([(name, CASES[name].shared) for name in names])
    rows = [check(name, answer, work, compiler, core)
            for name, answer in zip(names, answers, strict=True)]
    report = dict(rattle=pin, compiler_sha256=digest(compiler), cases=rows)
    (work / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
