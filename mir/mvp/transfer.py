"""Check packed simultaneous abstract transfer with both AnTT kernels."""
import os
import tempfile

import bootstrap
import projections
from compile import MIR, recheck, run
from frontend import need
from stage import reject

DEST = MIR.parent / "out/transfer"
IMPORTS = """use Mixer.TransferRun as Demo
use Mixer.TransferProof as Transfer
use Mixer.TransferRead as Read
use Mixer.TransferSelf as Self
from Mixer.Summary use Plan
use Mixer.Transfer as T
use Mixer.TransferChecks as Check
"""
DEMO = """
pub all-plans : Read.Correct output
all-plans = Read.universal output sound

pub same-code : (p : Plan) → Self.staged p ≡ T.compile p
same-code = Self.identical

pub completed : Demo.Completed table
completed = refl

abbrev pub chain : Demo.Chain table
chain = Demo.result table completed

pub demonstration : Transfer.Proof output table chain
demonstration = Transfer.prove output table matches linked chain

pub observations : Check.Observations table chain
observations = Check.observe output table chain demonstration

abbrev pub report : List ℕ
report = Demo.report table chain
"""


def render(raw):
    values = raw.strip().split(" ∷ ")
    need(len(values) == 34 and values[-1] == "[]", f"incomplete transfer report: {raw}")
    data = iter(map(int, values[:-1]))
    lines = [f"Initial words: {next(data)}",
             f"generator @{next(data)} → transfer compiler @{next(data)}"]
    for name, slots in (("swap", 2), ("three-strides", 5)):
        lines.append(f"{name} program @{next(data)}")
        for step in (1, 2, 3):
            handle = next(data)
            facts = ", ".join(("false", "true", "?")[next(data)] for _ in range(slots))
            lines.append(f"  {step} → @{handle}  [{facts}]")
    lines.append(f"Next free slot after three-strides: {next(data)}")
    return "\n".join(lines)


def main():
    report_path = DEST / "report.txt"
    report_path.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        lib = projections.build(DEST, env, IMPORTS, DEMO)
        limits = ["--step-limit", str(bootstrap.REPLAY_STEPS)]
        run("antt", "check", *limits, lib.parent, env=env)
        recheck(cache, [DEST], extra=("matches", "linked", "completed", "demonstration", "observations",
                                     "all-plans", "same-code"),
                include=("Mixer.TransferData.updates-ok", "Mixer.TransferData.vector-ok",
                         "Mixer.Transfer.correct", "Mixer.Transfer.sound", "Mixer.TransferProof.iteration",
                         "Mixer.TransferOptimize.schedules", "Mixer.TransferOptimize.mir",
                         "Mixer.TransferOptimize.no-more", "Mixer.TransferRead.decoded",
                         "Mixer.TransferSelf.identical", "Mixer.TransferSelf.compiled",
                         "Mixer.SoloSteps.outcome"), step_limit=bootstrap.REPLAY_STEPS)
        report = render(run("antt", "nf", "--whole", *limits, lib, "report", env=env))
        examples = (MIR / "src/TransferExamples.antt").read_text()
        reject(examples, "[ some false, some true ]", "[ some false, some false ]", "swapped", env)
        reject(examples, "T.transfer strides first ≡ fixed", "T.transfer strides first ≡ first", "second", env)
        reject((MIR / "src/TransferRun.antt").read_text(), "x.next e.root x.root", "x.next e.root f",
               "trial", env)
        reject((MIR / "src/TransferChecks.antt").read_text(),
               "r.strides.second.root ≡ some E.fixed", "r.strides.second.root ≡ some E.first",
               "observe", env)
        report_path.write_text(report + "\n")
        print(report)


if __name__ == "__main__":
    main()
