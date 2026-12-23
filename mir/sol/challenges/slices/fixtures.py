"""Independent Scheme expectations for the two borrowed-slice adapters."""
from itertools import product
import json
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
MAX = (1 << 64) - 1


def cases(name):
    if name == "frog":
        oracle = HERE.parents[1] / "frog-oracle"
        fixture = json.loads((oracle / "fixture.json").read_text())
        inputs = [xs for n in fixture["lengths"] for xs in product(fixture["alphabet"], repeat=n)]
        inputs.extend(xs for n in range(7) for xs in product((0, 1, 2**63, MAX), repeat=n))
        inputs.extend(case["heights"] for case in fixture["examples"] + fixture["u64_examples"])
        inputs.append((0, MAX, MAX, 0) * 5)
        answers = runpy.run_path(str(oracle / "check.py"))["arena_answers"](inputs)
        return zip(inputs, (answer for answer, _ in answers), strict=True)
    if name != "spaced":
        raise ValueError(name)
    inputs = [xs for n in range(7) for xs in product((0, 1, 7), repeat=n)]
    inputs.extend(((MAX,), (MAX, MAX), (MAX - 1, 0, 0, 1)))
    local = ROOT / ".tools/chez/usr"
    boot = next(local.glob("lib/csv*/*/scheme.boot"), None)
    chez = [local / "bin/chezscheme", "-b", boot] if boot else ["chezscheme"]
    rows = "".join("(" + " ".join(map(str, xs)) + ")\n" for xs in inputs)
    result = subprocess.run([*chez, "--script", HERE.parent / "spaced/oracle.ss"],
                            cwd=ROOT, input=rows, text=True, stdout=subprocess.PIPE, check=True)
    return zip(inputs, map(int, result.stdout.splitlines()), strict=True)
