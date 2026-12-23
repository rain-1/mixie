"""Build the combined MIR optimizer and apply it to itself and Climbing Stairs."""
import ast
import os
import re
import tempfile

import abstract as ai
import bootstrap
import execution
import reflect
import stack
import stairs
from compile import HEADER, HERE, MIR
from frontend import need

ROOT = MIR.parent / "out/combined"


def image(name, key):
    source = (ROOT / name / "src/Lib.antt").read_text()
    return ast.literal_eval(re.search(rf"^{key} = (.+)$", source, re.M)[1])


def exercise():
    seed = stairs.load("combined-raw", ROOT)
    engine = stairs.load("combined", ROOT)
    original, fixed = (image("combined", key) for key in ("supplied", "returned"))
    need(original != fixed and ai.optimize(seed, original, 3)[0] == fixed, "first generation")
    need(ai.optimize(engine, fixed, 3)[0] == fixed, "unstable self-application")
    client = image("client", "supplied")
    result = ai.optimize(engine, client, 3)[0]
    need(len(client) == 92 and len(result) == 75, "missing recurrence rewrite")
    need(ai.optimize(engine, result, 3)[0] == result, "unstable loop")
    near = client.copy()
    need(near[10] == 9, "missing addition")
    near[10] = 10  # subtraction
    need(ai.optimize(engine, near, 3)[0] == near, "rewrote a different recurrence")
    # Carry distinct 64-bit seeds through both calls and the overlapping
    # write, even at the boundary budgets. Limbs are biased by eight.
    for budget in (0, 16):
        variant, expected = client.copy(), result.copy()
        for i, j, limb in zip((75, 76, 56, 57), (65, 66, 55, 56),
                              (0, 0xFFFFFFFF, 0xABCDEF01, 42), strict=True):
            variant[i] = expected[j] = limb + 8
        need(ai.optimize(engine, variant, budget)[0] == expected, "seed substitution")
    arena = (bootstrap.Word * 65536)()
    arena[1:1 + len(client)] = client
    arena[-len(client):] = client  # stale match in the output region
    before = bytes(arena)
    for size, budget in ((16001, 3), (len(client), 17)):
        need(engine(arena, size, budget) == 0 and bytes(arena) == before, "invalid header")
    return result


def generate():
    work, claims = execution.prepare(ROOT, custom=True, extra_clients={"Combo": "combined"})
    src = work / "src"
    with (src / "Lib.antt").open("a") as entry:
        entry.write("pub mod CombinedDemo\npub mod CombinedClient\n")
    (src / "CombinedDemo.antt").write_text((HERE / "abstract/CombinedDemo.antt").read_text())
    template = (HERE / "abstract/CombinedClient.antt").read_text()
    source = HEADER + template.replace("-- IMAGE", reflect.returned(exercise()))
    claims.extend(["Mixer.PatternRead.linked", "Mixer.PatternResult.linked", "Mixer.MixProgram.analyze",
                   "Mixer.CombinedGuard.refused", "Mixer.CombinedPipeline.combine", "Mixer.CombinedPipeline.pipeline",
                   "Mixer.Combined.chain", "Mixer.Combined.run", "Mixer.Combined.total",
                   "Mixer.CombinedLaw.rewrite", "Mixer.CombinedLaw.compose", "Mixer.CombinedLaw.generated",
                   "Execution.Combo.exported", "Execution.Client.exported", "Mixer.StairResult.climbing",
                   "Mixer.StairSpec.strict", "Mixer.StairSpec.growth", "Mixer.StairSpec.example"])
    claims.extend("Execution.CombinedDemo." + name for name in
                  ["assembled", "seed", "rebuilt", "first", "again", "exists", "stable",
                   "later", "correct", "initial", "reuse", "refused"])
    claims.extend("Execution.CombinedClient." + name for name in
                  ["rebuilt", "client", "live", "decoded", "generated", "installed", "exported", "linked", "result",
                   "pipeline", "predicted"])
    return stairs.finish(ROOT, work, claims, *stairs.render(src / "CombinedClient.antt", source))


def build():
    ROOT.mkdir(parents=True, exist_ok=True)
    report = ROOT / "result.txt"
    report.unlink(missing_ok=True)
    (ROOT / "rolling.mir").unlink(missing_ok=True)
    raw = "Pipeline.compiled " + reflect.module(stairs.SOURCE.read_text())
    with tempfile.TemporaryDirectory() as cache:
        stack.run(ROOT, dict(os.environ, ANTT_CACHE_DIR=cache), {"client": raw}, 3, combined=True)
    rows = stairs.execute(*generate(), root=ROOT)
    text = f"""
15-function MIR optimizer · abstract interpretation followed by recurrence rewriting
Self-application at budget 3 removed one branch (152 → 151). All later generations are identical.
Climbing Stairs through the rebuilt entry (92 → 75 words)
Rattle transitions on the proved returning paths, including halt

{rows}

Native checks passed for self-application, a near miss, header limits and independent
binomial counts (recursive 0–24, generated 0–45 plus six larger inputs including wrap).
The proofs cover MIR. GCC and native execution were tested separately.
"""
    report.write_text(text)
    print(text)


if __name__ == "__main__":
    build()
