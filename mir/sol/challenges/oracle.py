"""Compare the Rattle challenge sources against the historical Scheme definitions."""

from itertools import product
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REFERENCES = {
    "climbing": ("climbing", "challenges/climbing.scm", (range(17),)),
    "strides": ("three-strides", "challenges/tiers/easy.scm", (range(14),)),
    "delannoy": ("delannoy", "challenges/arena/grids.scm", (range(7), range(7))),
}


def cases(name):
    """Return argument tuples and their Scheme results."""
    reference, source, axes = REFERENCES[name]
    arguments = list(product(*axes))
    local = ROOT / ".tools/chez/usr"
    boot = next(local.glob("lib/csv*/*/scheme.boot"), None)
    chez = [local / "bin/chezscheme", "-b", boot] if boot else ["chezscheme"]
    requests = "".join(f"({reference} {' '.join(map(str, args))})\n" for args in arguments)
    answers = subprocess.run(
        [*chez, "--script", ROOT / "mir/ten/reference.ss", f'(({reference} "{source}" #t))'],
        cwd=ROOT, input=requests, text=True, stdout=subprocess.PIPE, check=True,
    ).stdout.splitlines()
    return list(zip(arguments, map(int, answers), strict=True))


def check_source(name, work: Path, compiler: Path, cases_list):
    """Check all cases in interpreted MIR and native code, with a bad expected answer as control."""
    source = (HERE / name / f"{name}.rt").read_text()
    mains = list(re.finditer(r"(?m)^#\[total\]\nfn main\(\) -> u8 \{\n", source))
    if len(mains) != 1:
        raise ValueError(f"{name}: expected a single total main")
    main = mains[0]
    end = re.search(r"(?m)^\}", source[main.end():])
    if end is None:
        raise ValueError(f"{name}: could not find the end of main")
    suffix = source[main.end() + end.end():]
    if not 0 < len(cases_list) <= 255:
        raise ValueError(f"{name}: oracle requires between 1 and 255 cases")

    def run_harness(label, wrong_answer):
        crate = f"{name}_oracle_{label}"
        harness = work / f"{crate}.rt"
        checks = []
        for index, (args, answer) in enumerate(cases_list, start=1):
            operands = ", ".join(map(str, args))
            expected = answer + 1 if wrong_answer and index == 1 else answer
            checks.append(f"    if {name}({operands}) != {expected} {{ return {index}; }}\n")
        harness.write_text(source[:main.end()] + "".join(checks) + "    0\n}" + suffix)
        mir = work / f"{crate}.mir"
        result = work / f"{crate}.txt"
        binary = work / crate

        def run(step, artifact, *args):
            subprocess.run(
                [compiler, step, "--crate-name", crate, "--output", artifact,
                 "--threads", "2", *args],
                cwd=ROOT, check=True,
            )

        expected_status = int(wrong_answer)
        run("mir", mir, harness)
        run("interpret", result, mir)
        outcome = result.read_text().splitlines()
        if outcome != [f"returned {expected_status}"]:
            raise ValueError(f"{name}: unexpected interpreted {label} result {outcome}, see {harness}")
        run("build", binary, "--unproved", f"{crate}={harness}")
        status = subprocess.run([binary], cwd=ROOT).returncode
        if status != expected_status:
            raise ValueError(f"{name}: unexpected native {label} exit status {status}, see {harness}")

    run_harness("reference", False)
    run_harness("control", True)
    print(f"{name}: {len(cases_list)} Scheme comparisons passed in MIR and native code; "
          "negative control rejected", flush=True)
