"""Build proof-carrying dynamic programs from the ordinary Mixie portfolio."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import tempfile

import checks
import measure
from report import summarize
from proof import Certificate, IMPORTS, require

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "mvp"))
import compile as words
from compile import backend, run

OUT = HERE.parents[1] / "out/dp"


def build(dest, data, env):
    plan = Certificate(data)
    text = IMPORTS + words.HEADER + plan.render()
    dest.mkdir(parents=True, exist_ok=True)
    lib = words.project(dest, text)
    lib.write_text(text)
    (dest / "proposal.json").write_text(json.dumps(data, indent=2) + "\n")
    printed = run("antt", "nf", "--whole", lib, "bodies", env=env)
    trees = backend.decode(printed)
    signature = [(plan.locals, None)]  # exact checks this against SummaryWords.locals
    lib.write_text(text + words.certificate(signature, trees))
    run("antt", "check", lib.parent, env=env)
    (dest / "residual.mir").write_text(printed)
    c = dest / "compiled.c"
    c.write_text(backend.native(trees, signature))
    asm = dest / "compiled.s"
    run(*words.FLAGS, "-fPIC", "-S", c, "-o", asm)
    run(*words.FLAGS, "-shared", asm, "-o", dest / "test.so")
    run(*words.FLAGS, HERE / "run.c", asm, "-o", dest / "candidate")
    plan.stats = measure.compare(words, dest, env, signature, data[-1])
    (dest / "phases.json").write_text(json.dumps(plan.stats, indent=2) + "\n")
    return plan


THEOREMS = ("safe-layout", "checked-plan", "dp", "dp64", "layout-ok", "schedule-ok",
            "accelerated", "accelerated64", "no-extra-tests")


def standalone():
    data = json.loads((OUT / "custom.json").read_text())
    dest = OUT / "custom"
    with tempfile.TemporaryDirectory() as cache:
        plan = build(dest, data, dict(os.environ, ANTT_CACHE_DIR=cache))
        info = checks.test(dest / "test.so", plan, data[-1])
        words.recheck(cache, [dest], extra=THEOREMS)
    words.publish(dest)
    print(f"{plan.size} slots, {info['tier_cases']} exact examples and {info['extra']} extra word checks")
    print(plan.stats)
    print(dest / "compiled")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--custom", action="store_true", help="use standalone Scheme export")
    parser.add_argument("name", nargs="?", default=os.environ.get("CHALLENGE") or None)
    args = parser.parse_args()
    # The memoized reference may recurse through several helpers per input cell.
    sys.setrecursionlimit(30000)
    require(platform.machine() == "x86_64", "the native backend targets x86-64 Linux")
    if args.custom:
        return standalone()
    tasks = [json.loads(line) for line in (OUT / "tasks.jsonl").read_text().splitlines()]
    require(len(tasks) == len({row[0] for row in tasks}) == 220, "expected the complete tier corpus")
    # Use the snapshot only to audit selection after discovery, never to generate a plan.
    rows = (HERE.parents[1] / "challenges/tiers/baseline.scm").read_text().splitlines()
    expected = {r[0]: r[11] for line in rows if (r := line[1:].split())[10] == "recursive-summary"}
    require({n for n, _, p in tasks if p} == set(expected), "recursive-summary portfolio changed")
    selected = {n: (tier, p) for n, tier, p in tasks if p and args.name in (None, n)}
    require(selected, "no recursive-summary plan selected for this name")
    report = {}
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        for name, (tier, data) in selected.items():
            dest = OUT / name
            plan = build(dest, data, env)
            info = checks.test(dest / "test.so", plan, data[-1])
            report[name] = dict(tier=tier, normalization=data[0], original=expected[name], phases=plan.stats, **info)
            print(f"{name:<24} {plan.size:2} slots  {info['tier_cases']:3} tier cases  "
                  f"{len(info['differences'])} exact/word differences  "
                  f"{len(plan.stats['startup'])} startup, {plan.stats['before']} -> {plan.stats['after']} loop muxes", flush=True)
        words.recheck(cache, [OUT / n for n in selected], extra=THEOREMS)
    for name in selected:
        words.publish(OUT / name)
    target = OUT / args.name if args.name else OUT
    (target / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    if not args.name:
        (target / "phases.md").write_text(summarize(report))
    changed = [v["phases"]["conditions"] for v in report.values() if "conditions" in v["phases"]]
    if changed:
        totals = {k: sum(x[k] for x in changed) for k in changed[0]}
        print(f"{len(changed)} specialized loops over {totals['cases']} tier cases: "
              f"{totals['original']} -> {totals['staged']} condition evaluations, "
              f"{totals['fewer']} fewer, {totals['more']} more.")
    total = sum(v["tier_cases"] for v in report.values())
    diff = sum(len(v["differences"]) for v in report.values())
    extra = sum(v["extra"] for v in report.values())
    print(f"{len(report)}/220 certified. Exact scan matched {total}/{total} tier cases. "
          f"Native matched {total+extra}/{total+extra} word cases and {total-diff}/{total} exact tier answers.")


if __name__ == "__main__":
    main()
