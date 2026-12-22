"""Run the self-applied branch analyzer from packed bytes in linked Rattle MIR."""
import os
import tempfile

import bootstrap
import projections
from compile import MIR, recheck, run
from frontend import need
from stage import reject

DEST = MIR.parent / "out/analysis"
IMPORTS = """use Mixer.AnalysisRun as Demo
use Mixer.AnalysisPolicy as Policy
from Mixer.Summary use Plan
from std.Bool use false
use Mixer.Phases as Ph
from std.Option use some, none
"""
DEMO = """
pub completed : Demo.Completed table
completed = refl

abbrev pub chain : Demo.Chain table
chain = Demo.result table completed

pub demonstration : Demo.Proof output table chain
demonstration = Demo.prove output table matches linked chain

pub loaded-ok : Policy.Certified table chain
loaded-ok (some true) = Policy.read (Policy.observe table chain (some true)) (some true) refl refl
loaded-ok (some false) = Policy.read (Policy.observe table chain (some false)) (some false) refl refl
loaded-ok none = Policy.read (Policy.observe table chain none) none refl refl

pub any-plan : (p : Plan) (k : ℕ)
    → Ph.optimize-with (Policy.loaded table chain) p k ≡ Ph.optimize p k
any-plan = Policy.schedules table chain loaded-ok

abbrev pub report : List ℕ
report = Demo.report table chain
"""


def render(raw):
    values = raw.strip().split(" ∷ ")
    need(len(values) == 11 and values[-1] == "[]", f"incomplete analyzer report: {raw}")
    g, c, e, b, k, l, y, n, u, cursor = map(int, values[:-1])
    return "\n".join([
        f"Mixie(Mixie, Mixie) → generator @{g}",
        f"generator(A) → compiler @{c}",
        f"compiler(A) → self-analysis @{e}",
        f"self-analysis(shape) → branch @{b}, constructor @{k}, leaf @{l}",
        f"Next free slot in the branch arena: {cursor}",
        f"Branch handler @{b} on the DP policy",
        f"  true    → @{y}  left arm",
        f"  false   → @{n}  right arm",
        f"  unknown → @{u}  keep conditional",
    ])


def main():
    report_path = DEST / "report.txt"
    report_path.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        lib = projections.build(DEST, env, IMPORTS, DEMO)
        limits = ["--step-limit", str(bootstrap.REPLAY_STEPS)]
        run("antt", "check", *limits, lib.parent, env=env)
        recheck(cache, [DEST], extra=("matches", "linked", "completed", "demonstration",
                                     "loaded-ok", "any-plan"),
                include=("Mixer.StageAnalysis.recursive", "Mixer.StageAnalysis.specialized",
                         "Mixer.Phases.choice", "Mixer.SoloSteps.outcome", "Mixer.StageRun.invocation",
                         "Mixer.AnalysisPolicy.value", "Mixer.AnalysisPolicy.cost",
                         "Mixer.AnalysisPolicy.mir"), step_limit=bootstrap.REPLAY_STEPS)
        report = render(run("antt", "nf", "--whole", *limits, lib, "report", env=env))
        reject((MIR / "src/StageAnalysis.antt").read_text(),
               "policy = branch (symbol 0) walkL", "policy = branch (symbol 0) walkR", "yes", env)
        reject((MIR / "src/AnalysisFixture.antt").read_text(),
               "pack 280 (link 14 12)", "pack 280 (link 12 14)", "policy", env)
        reject((MIR / "src/StageRun.antt").read_text(),
               "Solo.Returned (link fs) (suc n)", "Solo.Returned (link fs) n", "invocation", env)
        reject(lib.read_text(), "Policy.observe table chain (some true)",
               "Policy.observe table chain (some false)", "loaded-ok", env)
        report_path.write_text(report + "\n")
        print(report)


if __name__ == "__main__":
    main()
