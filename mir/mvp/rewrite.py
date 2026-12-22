"""Boot Mixie and check the whole search-to-rewrite chain on one block per case."""
import os
import tempfile

import projections
from compile import MIR, recheck, run
from stage import reject

DEST = MIR.parent / "out/rewrite"
LIMIT = 600_000_000
IMPORTS = """use Mixer.RewriteRun as RR
use Mixer.RewriteProof as Proof
use Mixer.RewriteSchedule as Schedule
use Mixer.Phases as Phases
use Mixer.RewriteRead as Read
use Mixer.RewriteChecks as Check
use Mixer.TransferExamples as E
use Mixer.Summary as Expr
from Mixer.StageReplay use bind
from std.Bool use false
"""
DEMO = """
pub all-plans : Read.Correct output
all-plans = Read.universal output sound
"""
# Expectations occur only in theorem statements, after execution has been defined.
CASES = (
    ("copy", "Check.copy", 0, "(some (0, [ some true ]))", "[ Expr.lit (Expr.flag true) ]", "false", "none"),
    ("nested", "Check.nested", 0, "(some (0, [ some true, none ]))", "Check.simplified", "true", "(some 0)"),
    ("strides", "E.strides", 2, "(some (2, E.fixed))", "Check.steady", "true", "(some 2)"),
    ("cycle", "E.swap", 3, "none", "E.swap.updates", "false", "none"),
)


def example(name, plan, budget, found, rows, gain, decision):
    args = f"table {plan} {budget}"
    return f"""
pub completed-{name} : RR.Completed {args}
completed-{name} = refl

abbrev pub trial-{name} : RR.Chain {args}
trial-{name} = RR.trial {args} completed-{name}

pub machine-{name} : Proof.Proof output {args} trial-{name}
machine-{name} = Proof.prove output {args} trial-{name} matches linked

pub observed-{name} : Proof.observe {plan} {budget} trial-{name}
    ≡ some ({found}, ({rows}, {gain}))
observed-{name} = Proof.observed output {args} trial-{name} machine-{name}

pub decision-{name} : bind (Proof.observe {plan} {budget} trial-{name}) (λ v. some (Proof.decide v))
    ≡ some {decision}
decision-{name} = Proof.decision output {args} trial-{name} machine-{name}

pub schedule-{name} : Schedule.load {plan} {budget} trial-{name}
    ≡ some (Phases.optimize {plan} {budget})
schedule-{name} = Schedule.exact output {args} trial-{name} machine-{name}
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
                    for kind in ("completed", "machine", "observed", "decision", "schedule")]
        recheck(cache, [DEST], extra=("matches", "linked", "all-plans", *examples),
                include=("Mixer.Rewrite.expression", "Mixer.Rewrite.correct",
                         "Mixer.Rewrite.generated", "Mixer.RewriteCode.self",
                         "Mixer.RewriteCode.straight", "Mixer.RewriteRead.enough",
                         "Mixer.TreeRead.load", "Mixer.RewriteProof.decision",
                         "Mixer.TransferOptimize.gate", "Mixer.TransferOptimize.rewritten",
                         "Mixer.TransferOptimize.schedules", "Mixer.TransferOptimize.no-more",
                         "Mixer.TransferOptimize.mir", "Mixer.RewriteSchedule.value",
                         "Mixer.RewriteSchedule.no-more", "Mixer.RewriteSchedule.mir",
                         "Mixer.SoloSteps.outcome"), step_limit=LIMIT)
        src = (MIR / "src/RewriteChecks.antt").read_text()
        reject(src, "(flag true) ], false", "(flag true) ], true", "no-gain", env)
        reject(src, "simplified, true", "simplified, false", "arithmetic", env)
        reject(src, "7)) (read (slot 1)", "8)) (read (slot 1)", "arithmetic", env)
        reject(src, "steady, true", "steady, false", "strides", env)
        reject(src, "copy 0 ≡ none", "copy 0 ≡ some 0", "rejected", env)
        reject((MIR / "src/RewriteProof.antt").read_text(),
               "r.rewrite.next.bytes r.search.root", "r.rewrite.next.bytes r.rewrite.root", "prove", env)
        reject((MIR / "src/RewriteSchedule.antt").read_text(),
               "prefix p i (start p) es", "prefix p i (start p) p.updates", "assemble", env)
        lines = ["Kernel-checked observations from the final Rattle block"]
        for name, plan, budget, found, rows, gain, decision in CASES:
            lines.append(f"{name:<8} budget {budget}  search {found}  updates {rows}  saves {gain}  decision {decision}")
        report.write_text("\n".join(lines) + "\n")
        print(report.read_text(), end="")


if __name__ == "__main__":
    main()
