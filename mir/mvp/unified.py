"""Check optimizer self-application, fixed point and client execution in packed MIR."""
import os
import tempfile

import projections
from compile import MIR, recheck, run
from stage import reject

DEST = MIR.parent / "out/unified"
LIMIT = 300_000_000
IMPORTS = """use Mixer.Unified as Opt
use Mixer.UnifiedRun as Trial
use Mixer.UnifiedCompiler as UnifiedCompiler
use Mixer.UnifiedCost as Cost
use Mixer.UnifiedChecks as Checks
"""
DEMO = """
pub completed : Trial.Completed table
completed = refl

abbrev pub chain : Trial.Chain table
chain = Trial.trial table completed

pub demonstration : Trial.Proof output table chain
demonstration = Trial.prove output table matches linked chain

pub same-program : Trial.read chain.second.next chain.second.root ≡ some Opt.fast
same-program = demonstration.fixed

pub emitted : Trial.read chain.emit.next chain.emit.root ≡ some Trial.duplicate
emitted = demonstration.program

pub answer : Trial.read chain.execute.next chain.execute.root ≡ some (S.later S.pair Trial.datum Trial.datum)
answer = demonstration.answer

abbrev pub costs : List ℕ
costs = [ Cost.visits Opt.optimizer, Cost.visits Opt.fast, Cost.nodes Opt.optimizer,
    Cost.work Opt.optimizer Opt.optimizer, Cost.work Opt.fast Opt.optimizer ]
"""


def main():
    report = DEST / "report.txt"
    report.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        lib = projections.build(DEST, env, IMPORTS, DEMO)
        run("antt", "check", "--step-limit", str(LIMIT), lib.parent, env=env)
        recheck(cache, [DEST], extra=("matches", "linked", "completed", "demonstration",
                                     "same-program", "emitted", "answer"),
                include=("Mixer.Unified.correct", "Mixer.Unified.self", "Mixer.Unified.optimized",
                         "Mixer.Unified.stable", "Mixer.Unified.bootstrap", "Mixer.UnifiedCost.strict",
                         "Mixer.UnifiedCompiler.runs", "Mixer.UnifiedCompiler.rewriter",
                         "Mixer.UnifiedCompiler.search", "Mixer.UnifiedCompiler.words",
                         "Mixer.UnifiedPlan.schedules", "Mixer.UnifiedPlan.value",
                         "Mixer.UnifiedPlan.no-more", "Mixer.UnifiedChecks.profitable",
                         "Mixer.UnifiedChecks.rejected", "Mixer.UnifiedChecks.loop"),
                step_limit=LIMIT)
        raw = run("antt", "nf", lib, "costs", env=env)
        before, after, nodes, old, new = map(int, raw.strip().split(" ∷ ")[:-1])
        reject((MIR / "src/Unified.antt").read_text(), "test arg here loopL loopR",
               "test arg here loopR loopL", "computes", env, "BoundaryMismatch")
        reject((MIR / "src/UnifiedCost.antt").read_text(), "+ 2 * nodes", "+ 3 * nodes", "saved", env, "TacticRefused")
        reject((MIR / "src/UnifiedRun.antt").read_text(),
               "duplicate = later pair arg arg", "duplicate = later pair arg walkR", "optimized", env)
        reject((MIR / "src/UnifiedRun.antt").read_text(),
               "read r.second.next r.second.root", "read r.second.next seed.p", "prove", env)
        reject((MIR / "src/UnifiedChecks.antt").read_text(),
               "U.select E.strides 1", "U.select E.strides 2", "too-early", env)
        text = (f"Step visits per dynamic node {before} → {after}\n"
                f"Optimizing the optimizer ({nodes} nodes) {old} → {new} syntax visits\n"
                "O(O) = fast, fast(fast) = fast\n"
                "fast(client) = pair(arg, arg)\n"
                "client(quote arg) = pair(quote arg, quote arg)\n"
                "Tree gate retains no-gain and exhausted plans, accepts depths 0 and 2.\n")
        report.write_text(text)
        print(text, end="")


if __name__ == "__main__":
    main()
