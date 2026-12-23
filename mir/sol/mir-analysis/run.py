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
use MIRAnalysis.Agreement as DPProof
use MIRAnalysis.Result as Result
use Mixer.DP as DP
use MIRAnalysis.Codec as E
use MIRAnalysis.Machine as M
use MIRAnalysis.Legacy as L
use Mixer.TenInputs as T
from Mixer.Arena use num
from Mixer.StageLink use frame
from Mixer.Words use Code, link
from Mixer.ReflectCodec use encode
from Prim.Native.Nat use ℕ
from RattleDenotation.Program use enter
from RattleTrees.Tree use pure
from std.Bool use Bool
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

abbrev body : Code
body = elim (T.program source) [ [ (_, p) ] ↦ p | _ ↦ end ]

abbrev locals : ℕ
locals = elim (T.program source) [ [ (n, _) ] ↦ n | _ ↦ 0 ]

abbrev fits : Bool
fits = DPProof.fitting capacity body

abbrev pub fit-flag : ℕ
fit-flag = std.Bool.cond fits 1 0

abbrev pub dp-result : ℕ
dp-result = Result.code (DP.analyze body)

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

pub dp-agreement : fits ≡ true →
    enter (link [ A.analyzer capacity ]) (M.invocation (E.args capacity rows)) ≡
      frame (pure (num (DPProof.diagnostic body)))
unfolding admitted
dp-agreement fit = DPProof.admitted-entry capacity locals body source (encode (T.program source))
    admitted refl (DPProof.fit-witness capacity body fit)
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
    capture(test / "revision.txt", ["git", "rev-parse", "HEAD"])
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
    replay_kernel(test, env, [
        "AnalyzerInput.admitted", "AnalyzerInput.singleton", "AnalyzerInput.agreement", "AnalyzerInput.dp-agreement",
    ])

    def nf(name):
        return capture(test / f"{name}.mir", [TOOLS / "antt", "nf", "--whole", source, name], env)[0]

    [body] = decode(nf("executable"))
    packed = [int(n) for n in decode(nf("packet"))]
    width = int(nf("width"))
    result = int(nf("expected"))
    invoke, _ = build(test, "analyzer", body, width)
    actual = invoke(packed)
    require(actual == result and actual < len(PLANS), f"Analyzer returned {actual}, reference returned {result}")
    flag = int(nf("fit-flag"))
    require(flag in (0, 1), f"Unexpected resource flag {flag}")
    fits = flag == 1
    dp = int(nf("dp-result"))
    if fits:
        require((0 if actual == 4 else actual) == dp, f"Analyzer returned {actual}, Mixer.DP.analyze returned {dp}")
    else:
        require(actual == 5, f"Expected explicit budget exhaustion, got {actual}")
    (test / "result.json").write_text(json.dumps({
        "capacity": options.capacity, "fits": fits, "result": actual, "mixer_dp": dp,
    }, indent=2) + "\n")
    print(f"{PLANS[actual]} (code {actual})")
    print(test)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
