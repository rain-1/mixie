"""Generate and double-check single-invocation bounded searches in linked MIR."""
import os
import tempfile

import projections
from compile import MIR, recheck, run
from stage import reject

DEST = MIR.parent / "out/search"
LIMIT = 300_000_000
IMPORTS = """use Mixer.SearchRun as Search
use Mixer.SearchChecks as Check
use Mixer.SearchRead as Read
use Mixer.SearchGuarantees as Guarantee
use Mixer.TransferExamples as E
from Mixer.Phases use start
from std.Option use some, none
"""
DEMO = """
pub all-plans : Read.Correct output
all-plans = Read.universal output sound
"""
# Each expected result occurs only in a final theorem about the returned bytes.
CASES = (
    ("immediate", "Check.direct", 0, "(some (0, [ some true ]))", "(some 0)"),
    ("no-gain", "Check.blank", 0, "(some (0, []))", "none"),
    ("cycle", "E.swap", 3, "none", "none"),
    ("short", "E.strides", 1, "none", "none"),
    ("exact", "E.strides", 2, "(some (2, E.fixed))", "(some 2)"),
    ("frozen", "E.strides", 3, "(some (2, E.fixed))", "(some 2)"),
)


def example(name, plan, budget, expected, decision):
    args = f"table {plan} {budget}"
    call = f"table {plan} (start {plan}) {budget}"
    return f"""
pub completed-{name} : Check.Completed {args}
completed-{name} = refl

abbrev pub run-{name} : Search.Run {call}
run-{name} = Check.trial {args} completed-{name}

pub machine-{name} : Search.Proof output {call} run-{name}
machine-{name} = Search.prove output table matches linked {plan} (start {plan}) {budget} run-{name}

pub observed-{name} : Check.Observed {args} run-{name} {expected}
observed-{name} = Check.observe output {args} run-{name} machine-{name}

pub decision-{name} : Guarantee.decision {plan} {budget}
    run-{name}.result.next.bytes run-{name}.result.root ≡ some {decision}
decision-{name} = Guarantee.agrees {plan} {budget} run-{name}.result.next.bytes
    run-{name}.result.root observed-{name}
"""


def main():
    report = DEST / "report.txt"
    report.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        demo = DEMO + "".join(example(*case) for case in CASES)
        lib = projections.build(DEST, env, IMPORTS, demo)
        run("antt", "check", "--step-limit", str(LIMIT), lib.parent, env=env)
        examples = [kind + "-" + case[0] for case in CASES
                    for kind in ("completed", "machine", "observed", "decision")]
        recheck(cache, [DEST], extra=("matches", "linked", "all-plans", *examples),
                include=("Mixer.SearchEqual.correct", "Mixer.Search.executes",
                         "Mixer.SearchCompile.identical", "Mixer.SearchCompile.executes",
                         "Mixer.SearchGuarantees.minimal", "Mixer.SearchGuarantees.exhausted",
                         "Mixer.Search.certified", "Mixer.SearchChecks.never",
                         "Mixer.TransferOptimize.decision", "Mixer.TransferOptimize.schedules",
                         "Mixer.TransferOptimize.no-more", "Mixer.TransferOptimize.mir",
                         "Mixer.SoloSteps.outcome"), step_limit=LIMIT)
        reject((MIR / "src/SearchCode.antt").read_text(),
               "terminal = test (quote (branch (symbol 0)",
               "terminal = test (quote (branch (symbol 1)", "last", env)
        src = (MIR / "src/SearchChecks.antt").read_text()
        reject(src, "4 ≡ some (2, E.fixed)", "4 ≡ some (4, E.fixed)", "frozen", env)
        reject(src, "1 ≡ none", "1 ≡ some (1, E.first)", "exhausted", env)
        reject(src, "blank [ none ] 1 ≡ some (1, [])", "blank [ none ] 1 ≡ some (0, [])",
               "longer", env)
        reject(src, "O.analyze blank 3 ≡ none", "O.analyze blank 3 ≡ some 0",
               "reject-unprofitable", env)
        lines = ["Kernel-checked observations from packed MIR"]
        for name, plan, budget, expected, decision in CASES:
            lines.append(f"{name:<10} {plan:<15} budget {budget}  →  {expected:<26}  optimizer {decision}")
        report.write_text("\n".join(lines) + "\n")
        print(report.read_text(), end="")


if __name__ == "__main__":
    main()
