#!/usr/bin/env python3
"""Certify a Words-admitted MIR table, then run the emitted analyzer."""

import argparse
import json
import os
from pathlib import Path
import tempfile

from replay import CAPACITY, PROJECT, ROOT, TOOLS, build, capture, check_rattle, decode, replay_kernel, require
from compile import HEADER

PLANS = ["unknown (unmatched)", "suffix", "grid", "grid with diagonal",
         "unknown (barrier)", "unknown (budget)"]

PROBE = """
use MIRAnalysis.Analysis as A
use MIRAnalysis.Codec as E
use MIRAnalysis.Machine as M
use MIRAnalysis.Legacy as L
use Mixer.MIRFront as F
use Mixer.TenInputs as T
from Mixer.Arena use num
from Mixer.StageLink use frame
from Mixer.Words use link
from Prim.Native.Nat use ℕ
from RattleDenotation.Program use enter
from RattleTrees.Tree use pure
from std.Option use some, none

abbrev source : List Function
source = SOURCE

abbrev capacity : ℕ
capacity = CAPACITY

pub admitted : T.Ready source
admitted = record { program = T.program source; parsed = refl; valid = refl; fed = refl; exact = refl }

abbrev rows : List E.Row
rows = elim (E.table source) [ some xs ↦ xs | none ↦ [] ]

pub singleton : E.table source ≡ some rows
singleton = refl

abbrev pub packet : List ℕ
packet = E.packet capacity rows

abbrev pub executable : List Body
executable = [ (A.analyzer capacity).body ]

abbrev pub width : ℕ
width = A.width capacity

abbrev pub expected : ℕ
expected = L.reference capacity (E.used capacity rows) rows

pub agreement : enter (link [ A.analyzer capacity ]) (M.invocation (E.args capacity rows)) ≡ frame (pure (num expected))
agreement = E.reference-agreement capacity rows
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mir", type=Path, help="trusted AnTT expression of type List Function")
    parser.add_argument("--capacity", default=CAPACITY, type=int, choices=range(25), metavar="0..24")
    options = parser.parse_args()
    base = ROOT / "out" / "sol" / "mir-analysis"
    base.mkdir(parents=True, exist_ok=True)
    test = Path(tempfile.mkdtemp(prefix="input-", dir=base))
    check_rattle(test)
    (test / "src").mkdir()
    config = json.loads((PROJECT / "antt-project.json").read_text())
    config["name"] = "AnalyzerInput"
    config["mounts"] = {name: str((PROJECT / folder).resolve()) for name, folder in config["mounts"].items()}
    config["mounts"]["MIRAnalysis"] = str(PROJECT)
    (test / "antt-project.json").write_text(json.dumps(config))
    source = test / "src" / "Lib.antt"
    # Replace the capacity before inserting user text so source spelling is preserved.
    source.write_text(HEADER + PROBE.replace("CAPACITY", str(options.capacity))
                      .replace("SOURCE", options.mir.read_text().strip()))
    env = dict(os.environ, ANTT_CACHE_DIR=str(test / "cache"))
    capture(test / "surface.log", [TOOLS / "antt", "check", "-j", "3", source.parent], env)
    replay_kernel(test, env, ["AnalyzerInput.admitted", "AnalyzerInput.singleton", "AnalyzerInput.agreement"])

    def nf(name):
        return capture(test / f"{name}.mir", [TOOLS / "antt", "nf", "--whole", source, name], env)[0]

    [body] = decode(nf("executable"))
    packed = [int(n) for n in decode(nf("packet"))]
    width = int(nf("width"))
    result = int(nf("expected"))
    invoke, _ = build(test, "analyzer", body, width)
    actual = invoke(packed)
    require(actual == result and actual < len(PLANS), f"Analyzer returned {actual}, reference returned {result}")
    print(f"{PLANS[actual]} (code {actual})")
    print(test)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
