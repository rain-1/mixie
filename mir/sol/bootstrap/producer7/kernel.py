"""Audit the local-to-global execution theorem in both AnTT kernels."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "checked5"))
from specialize import setup, CORE, PROJECT, IMPORTS, definitions

with tempfile.TemporaryDirectory() as work:
    source, cache, env = setup(Path(work), definitions() + [(HERE / "Simulation.antt").read_text()])
    source.write_text(IMPORTS + source.read_text())
    subprocess.run(["antt", "check", source.parent], env=env, check=True)
    names = ("normalize", "advance", "simulation", "producer-law", "lift-row", "preserve", "specialization",
             "trace-stable", "trace-entry", "successful-specialization")
    flags = [v for item in names for v in ("--show", PROJECT+"."+item)]
    report = subprocess.run([*CORE, "both", *flags, cache], text=True, stdout=subprocess.PIPE, check=True)
    lines = [line for line in report.stdout.splitlines() if line.startswith("-- it rests on ")]
    if len(lines) != len(names) or not all(line.endswith("; axioms: none") for line in lines):
        raise ValueError("missing or nonempty kernel audit")
    print("PASS both kernels checked the ten induction claims without axioms")
