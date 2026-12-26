"""Inspect the stock and shared-addition proof artifacts outside timed trials."""
import argparse
import difflib
from pathlib import Path
import tempfile

from run import BASE, CLAIMS, CORE, IMPORTS, ORIGINAL, PROJECT, SHARED, definitions, measure, setup

BRIDGE = """
pub successors-add-unshared : (args : List ℕ) (p : Predicate)
    (x y z pc : ℕ) (r : Memory) →
    successors args p (add x y z) pc r ≡
    on-success (ltb (r y + r z) 18446744073709551616) (p (pc + 1) (put r x (r y + r z)))
successors-add-unshared args p x y z pc r = refl
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path)
    args = parser.parse_args()
    args.reports.mkdir(parents=True, exist_ok=True)
    stock = (BASE / "producer7/Simulation.antt").read_text()
    flags = [value for claim in CLAIMS for value in ("--show", f"{PROJECT}.{claim}")]
    public = {}
    for label, text in (("stock", stock), ("candidate", stock.replace(ORIGINAL, SHARED))):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            source, cache, env = setup(work, definitions() + [text + BRIDGE])
            source.write_text(IMPORTS + source.read_text())
            measure(["antt", "check", "-j", "1", str(source.parent)], env, work, "setup", timed=False)
            dual = [*CORE, "both", "-j", "1", *flags]
            public[label] = measure([*dual, str(cache)], env, work, "both", timed=False)
            bridge = measure([*CORE, "both", "-j", "1", "--show", PROJECT + ".successors-add-unshared",
                              str(cache)], env, work, "bridge", timed=False)
            if sum(line.endswith("; axioms: none") for line in bridge.splitlines()) != 1:
                raise ValueError("missing axiom-free bridge")
            (args.reports / f"{label}-bridge.txt").write_text(bridge)
            core = work / "standalone.core.antt"
            core.write_text(measure(["antt", "print", "--standalone", "-j", "1", str(source)],
                                    env, work, "standalone", timed=False))
            try:
                timings = measure(["antt", "check", "--timings", "--allow-native-ext", "nat",
                                   "-j", "1", str(core)], env, work, "diagnostic", timed=False)
            except RuntimeError as err:
                timings = str(err)
            (args.reports / f"{label}-diagnostic.txt").write_text(timings)
    diff = difflib.unified_diff(public["stock"].splitlines(keepends=True),
                                public["candidate"].splitlines(keepends=True))
    (args.reports / "public.diff").write_text("".join(diff))


if __name__ == "__main__":
    main()
