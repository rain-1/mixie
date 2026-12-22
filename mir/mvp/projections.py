"""Generate and kernel-check the closed DUP and ID projections example."""
import os
import tempfile

import backend
import bootstrap
import correspondence
from compile import HERE, MIR, certificate, recheck, run
from frontend import need
from stage import reject

DEST = MIR.parent / "out/projections"
IMPORTS = """use Mixer.StageDemo as Demo
use Mixer.StageFixture as Fixture
"""
DEMO = """
pub completed : Demo.Completed table
completed = refl

abbrev pub chain : Demo.Chain table
chain = Demo.result table completed

pub demonstration : Demo.Proof output table chain Fixture.twice (λ x. x)
demonstration = Demo.prove output table matches linked chain

-- The two results may occupy the same address in separate arenas.
-- State the second result on its own bytes for a targeted negative test.
pub quoted-result : Trace.Holds Fixture.start chain.dup.box.next.bytes
    chain.dup.box.root (Fixture.twice Fixture.box)
quoted-result = demonstration.duplicate.box

abbrev pub report : List ℕ
report = Demo.report table chain
"""


def build(dest, env, imports=IMPORTS, demo=DEMO):
    program, lib = bootstrap.module(dest, HERE / "mixie.word", True)
    table = backend.decode(bootstrap.normal(lib, "bodies", env))
    source = imports + bootstrap.IMPORTS + correspondence.IMPORTS + lib.read_text()
    source += certificate(program, table) + bootstrap.REFINEMENT
    source += correspondence.certificate(program, table) + demo
    lib.write_text(source)
    return lib


def render(raw):
    """Format AnTT's observations only after both kernels accept the proof."""
    values = raw.strip().split(" ∷ ")
    need(len(values) == 19 and values[-1] == "[]", f"incomplete projections report: {raw}")
    generator, compiler, *results = map(int, values[:-1])
    inputs = {8: "arg", 28: "quote(arg)", 29: "pair(arg, quote(arg))"}

    def display(word, code=False):
        desc, left, right = word & 0xFFFFFFFF, (word >> 32) & 65535, word >> 48
        names = {8: "x"} if code else inputs
        if word == 0:
            return names[8]
        if desc == 7 and right == 0:
            return f"quote({names[left]})"
        need(desc == 9, f"unexpected node descriptor {desc}")
        return f"pair({names[left]}, {names[right]})"

    lines = [f"Mixie(Mixie, Mixie)  → generator @{generator}",
             f"generator(language)  → compiler @{compiler}"]
    for source, base in (("DUP", 0), ("ID", 8)):
        program, word = results[base:base + 2]
        lines.extend(["", f"compiler({source}) → @{program}   x ↦ {display(word, code=True)}"])
        for j, datum in enumerate(inputs.values(), 1):
            offset = base + 2 * j
            handle, word = results[offset:offset + 2]
            lines.append(f"  {datum:<23} → {display(word)}  @{handle}")
    return "\n".join(lines)


def main():
    report_path = DEST / "report.txt"
    report_path.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        lib = build(DEST, env)
        limits = ["--step-limit", str(bootstrap.REPLAY_STEPS)]
        run("antt", "check", *limits, lib.parent, env=env)
        recheck(cache, [DEST], extra=("matches", "linked", "projections-upstream",
                                     "completed", "demonstration", "quoted-result"), step_limit=bootstrap.REPLAY_STEPS)
        # No expected handles, final bytes or intermediate trees are inputs
        # to the check. This normal form is solely for the human-readable demo.
        raw = run("antt", "nf", "--whole", *limits, lib, "report", env=env)
        report = render(raw)
        reject((MIR / "src/StageFixture.antt").read_text(),
               "pack 24 (link 24 8)", "pack 280 (link 24 8)", "interpreter", env)
        reject(lib.read_text(), "Fixture.twice (λ x. x)", "(λ x. x) (λ x. x)", "demonstration", env)
        reject(lib.read_text(), "(Fixture.twice Fixture.box)", "(Fixture.twice S.arg)",
               "quoted-result", env)
        report_path.write_text(report + "\n")
        print(report)


if __name__ == "__main__":
    main()
