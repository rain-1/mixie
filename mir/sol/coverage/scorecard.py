"""Join the original Scheme manifest, its work archive and fresh replay evidence."""

import argparse
from collections import Counter
import csv
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
import re
import subprocess

from replay import ARENA_GRID, ARENA_SUFFIX, BASE, HERE, PIN, ROOT, SIBLINGS, load, require

SIZE = 220
TIERS = {"easy": 67, "medium": 108, "hard": 45}
ARENA = set(ARENA_SUFFIX + ARENA_GRID)
NEXT = {
    "suffix": ("bounded reads and live locals with input preservation", "normalized suffix plan → checked MIR"),
    "mode-suffix": ("scalar mode state and bounded reads", "finite-mode lowering with live-state invariant"),
    "output-scan": ("ordered result construction and input preservation", "checked output construction"),
    "grid": ("two read-only input slices and a row of live cells", "input-aware rolling-row recurrence"),
    "grid-modes": ("multiple rows or mode cells, with old cells retained", "multimode or wider-lag rolling rows"),
    "grid-linear": ("two input cursors and bounded loads", "checked paired cursor loop"),
    "tree": ("read-only tree layout and traversal stack", "checked tree fold and frame invariant"),
    "tree-structural": ("track paired subtrees or allocate a result tree", "tree shape and ownership invariant"),
    "keyed": ("private index and preservation of query order when batched", "verified keyed index with framing"),
    "ordered": ("private ordered index and tie or range semantics", "verified ordered order-statistic index"),
    "neighbors": ("private frontier or event state with result order preserved", "verified frontier/event state and output"),
    "prefix": ("private prefix summaries, queue or moving index", "checked prefix/window state and expiry"),
    "window": ("bounded cursors and private window state", "checked window updates with input framing"),
    "interval": ("dependency-ordered interval storage and protected input", "checked interval schedule and cell lifetimes"),
    "numeric-state": ("private support/table indexed by evolving numeric state", "checked value-dependent state bounds"),
    "branch-history": ("private projection or finite moment state", "verified branch projection or moment rule"),
    "dag": ("private adjacency and topological table preserving edge multiplicity", "checked DAG order and indexed lookups"),
    "candidate": ("bounded scans and candidate dominance state", "checked candidate pruning or scan invariant"),
    "consumable": ("read-only input plus private consumable counts", "checked consumption of matching keys"),
}

# Diagnostic groupings for where a verified implementation would need a rule.
# Use the historical plan as a clue when present, and override for distinctions
# exposed by the original recurrence, including all eight Scheme declines.
GROUPS = {
    "suffix": "recursive-summary",
    "grid": "grid",
    "grid-modes": "grid-modes live-rows",
    "grid-linear": "single-path",
    "tree": "tree tree-modes",
    "keyed": "index indexed-view membership",
    "ordered": "threshold",
    "output-scan": "list-builder responses",
    "neighbors": "frontier events grouped-scan",
    "prefix": "endpoints live-moments live-return moving-index ordered-region",
    "window": "rolling-fold window-registers",
    "numeric-state": "budget support-box support-strip translations",
    "branch-history": "branches path-summary",
    "candidate": "refinement checkpoints simulation",
}
PLAN_GROUP = {kind: group for group, kinds in GROUPS.items() for kind in kinds.split()}
OVERRIDES = {
    "mode-suffix": "alternating-colors",
    "grid-linear": "mismatches zip-distance zip-product",
    "tree": "flip-to-sort balanced-splits",
    "tree-structural": "mirror-symmetry reflect-tree",
    "ordered": "nearest-distance hiring-threshold overtake-bill reward-below right-ranks",
    "prefix": "equal-sum-splits",
    "numeric-state": "prefix-repairs",
    "window": "longest-distinct container-water",
    "interval": "burst-chain merge-piles palindrome-pieces longest-palindrome",
    "dag": "increasing-paths",
    "consumable": "disjoint-sum-pairs",
    "keyed": "distinct-words closest-repeat",
}
PROGRAM_GROUP = {name: group for group, names in OVERRIDES.items() for name in names.split()}


@dataclass(frozen=True)
class Task:
    name: str
    cohort: str
    tier: str
    family: str
    profile: str
    target: str
    size: int
    path: str
    constructor: str

    def metadata(self):
        return self.cohort, self.tier, self.family, self.profile, self.target, self.size

    def source(self):
        file = ROOT / self.path
        if self.family == "pilot":
            require(file.is_file(), f"missing original source {file}")
            return f"{self.path}#L1"
        pattern = re.compile(r"^ ?\(\(?" +
                             re.escape(self.name) + r"\s")
        lines = [i for i, line in enumerate(file.read_text().splitlines(), 1) if pattern.match(line)]
        require(len(lines) == 1, f"missing or ambiguous source location for {self.name}")
        return f"{self.path}#L{lines[0]}"


@dataclass(frozen=True)
class Work:
    name: str
    original: int
    generated: int | None
    origin: str
    plan: str
    outcome: str
    cases: int


def unique(rows, label):
    result = {}
    for fields in rows:
        name = fields[0]
        require(name not in result, f"duplicate {label} row for {name}")
        result[name] = fields
    require(len(result) == SIZE, f"expected {SIZE} {label} rows, got {len(result)}")
    return result


def corpus(text):
    rows = [line.split("\t") for line in text.splitlines()]
    require(all(len(row) in (9, 13) for row in rows), "malformed Scheme manifest or baseline row")
    manifest = unique((r for r in rows if len(r) == 9), "manifest")
    history = unique((r for r in rows if len(r) == 13), "baseline")
    require(manifest.keys() == history.keys(), "manifest and baseline names differ")
    tasks = {}
    work = {}
    for name, row in manifest.items():
        cname, cohort, tier, family, profile, target, n, path, constructor = row
        task = Task(cname, cohort, tier, family, profile, target, int(n), path, constructor)
        rname, cohort, tier, family, profile, target, n, before, after, origin, plan, outcome, cases = history[name]
        require(task.metadata() == (cohort, tier, family, profile, target, int(n)),
                f"baseline metadata disagrees with manifest for {name}")
        require(int(before) > 0 and int(cases) > 0, f"invalid original observations for {name}")
        if outcome == "declined":
            require((after, origin, plan) == ("#f", "#f", "#f"), f"decline has a plan for {name}")
        else:
            require(outcome in {"win", "no-saving", "growth-miss"} and
                    origin in {"base", "lesson"} and plan in PLAN_GROUP and int(after) > 0,
                    f"invalid Scheme plan observations for {name}")
            require(outcome == "growth-miss" or (int(after) < int(before)) == (outcome == "win"),
                    f"inconsistent shared work for {name}")
        tasks[name] = task
        work[name] = Work(rname, int(before), None if after == "#f" else int(after),
                          origin, plan, outcome, int(cases))
    require(Counter(t.tier for t in tasks.values()) == TIERS, "original tier counts changed")
    require(PROGRAM_GROUP.keys() <= tasks.keys(), "diagnostic grouping contains unknown programs")
    return tasks, work


def read_corpus():
    chez = ROOT / ".tools/chez/usr"
    boot = next(chez.glob("lib/csv*/*/scheme.boot"), None)
    scheme = [chez / "bin/chezscheme", "-b", boot] if boot else ["chezscheme"]
    command = [*scheme, "--script", HERE / "corpus.ss"]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
    return corpus(result.stdout)


def validate(evidence, work):
    require((evidence["base"], evidence["rattle"], evidence["siblings"]) == (BASE, PIN, SIBLINGS),
            "replay evidence pins differ")
    summary = evidence["summary"]
    require(summary.keys() == {name for name, row in work.items() if row.plan == "recursive-summary"}
            and len(summary) == 55, "missing or unexpected Scheme summary evidence")
    require(evidence["arena"].keys() == ARENA, "missing or unexpected arena evidence")
    require(evidence["extra"].keys() == {"climbing", "frog-energy"}, "missing special-case evidence")
    for name, row in summary.items():
        require(row["normalization"] in {"direct", "guarded"} and row["tier_cases"] >= work[name].cases and
                row["word_extra"] > 0 and 0 <= row["exact_differences"] <= row["tier_cases"]
                and (not row["shared_difference"] or row["exact_differences"] > 0),
                f"missing or inconsistent summary observations for {name}")
    for name, row in evidence["arena"].items():
        mir = row["mir"]
        require(row["cases"] > 0 and row["stress"] >= 0 and
                0 < mir["optimized_statements"] < mir["source_statements"] and
                mir["source_calls"] > 0 and mir["optimized_calls"] == 0,
                f"incomplete arena observations for {name}")


def original_effects(task):
    if task.profile == "tree":
        domain = "immutable tree"
    elif task.profile in {"grid", "wild", "repeats"}:
        domain = "two immutable lists"
    elif task.profile in {"keys", "records", "dag"}:
        domain = "immutable data and query batch"
    else:
        domain = "immutable list"
    if task.constructor == "cons":
        return f"{domain} with pair construction in source"
    return domain


def recurrence(task, historical, summary):
    group = PROGRAM_GROUP.get(task.name, PLAN_GROUP.get(historical.plan))
    require(group in NEXT, f"missing diagnosis for {task.name}")
    if summary:
        modes = " with finite parameter modes" if summary["parameterized"] else ""
        return (f"equations {summary['equations']}{modes} · call lag ≤ {summary['lag']} · "
                f"head offset {summary['lookahead'] if summary['lookahead'] >= 0 else 'unused'} · "
                f"{summary['slots']} slots"), group
    return group, group


def proof_fields(name, summary, arena):
    source, proof, admission, transform = [], [], [], []
    if summary:
        source.append(f"{summary['normalization']} Scheme equations")
        proof.append("exact/word recurrence induction")
        admission.append("SummaryWords accepted generated scan")
        transform.append("recurrence → scan · Words → residual MIR (separate laws)")
    if arena:
        source.append(f"mir/ten/{name}.mir")
        proof.append("recursive MIR task contract")
        admission.append("exact arena table installed by DPInstall")
        transform.append("recursive MIR → call-free MIR with result and arena preserved")
    if name == "climbing":
        source.append("stairs.word (list length model)")
        proof.append("list length bridge and bounded Words contract")
        admission.append("exact Words template matched")
        transform.append("Words recurrence → loop with result and arena preserved")
    if name == "frog-energy":
        proof.append("natural-height legal-route minimum")
    if name == "paths":
        source.append("RIV-33 production paths.rt quote")
        proof.append("production Rattle source contract")
        admission.append("Rattle production verdict · reference Words declined")
    if name in ARENA_SUFFIX:
        transform.append("RIV-34 generic suffix instance")
    if name in ARENA_GRID:
        transform.append("RIV-36 checked row instance")
    if name == "delannoy":
        transform.append("DP then effect simplification (RIV-58)")
    if name == "paths":
        transform.append("production DP link outside RIV-48 snapshot (see RIV-39)")
    return tuple(" · ".join(field) or "unsupported" for field in (source, proof, admission, transform))


def performance(name, summary, arena, extra):
    observations = []
    if summary:
        count = summary["exact_differences"]
        shared = " including the shared input" if summary["shared_difference"] else ""
        observations.append(f"Summary {summary['tier_cases']} exact cases, "
                            f"{summary['word_extra']} extra word cases · word/exact differences {count}{shared}")
    if arena:
        mir = arena["mir"]
        observations.append(f"Arena {mir['source_statements']} → {mir['optimized_statements']} MIR statements · "
                            f"{mir['source_calls']} → {mir['optimized_calls']} calls · "
                            f"{arena['cases']} native comparisons + {arena['stress']} stress")
    if name == "climbing":
        row = extra[name]
        observations.append(f"Words n={row['n']}: {row['source_transitions']} → "
                            f"{row['target_transitions']} proved returning-path transitions")
    if name == "frog-energy":
        row = extra[name]
        observations.append(f"Route oracle {row['exhaustive_cases']} exhaustive + "
                            f"{row['example_cases'] + row['u64_cases']} explicit comparisons")
    return " · ".join(observations) or "no formal-track measurement"


def next_rule(name, group, summary, arena):
    if name == "paths":
        return "see RIV-39 for production admission beyond this snapshot"
    if name == "frog-energy":
        return "third input lookahead and bounds for both candidate costs"
    if name == "climbing":
        return "derive and admit the numeric recurrence from the original list input"
    if name == "prefix-repairs":
        return "exchange proof for a feasible-prefix heap schedule"
    if arena:
        return "checked Scheme-to-arena lowering within the word and slice premises"
    if summary:
        return NEXT["suffix"][1]
    return NEXT[group][1]


def render(tasks, work, evidence):
    validate(evidence, work)
    stream = StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("Program", "Original source", "Cohort", "Tier", "Family", "Profile",
                     "Recurrence group", "Recurrence", "Source effects", "Target effect obligations",
                     "Formal-track source representations", "Proof", "Admission", "Transformation",
                     "Next missing rule", "Scheme plan", "Scheme origin", "Scheme outcome", "Scheme growth target",
                     "Shared size", "Scheme original work", "Scheme generated work",
                     "Scheme small cases", "Performance"))
    for name, task in tasks.items():
        history = work[name]
        summary = evidence["summary"].get(name)
        arena = evidence["arena"].get(name)
        extra = evidence["extra"]
        description, group = recurrence(task, history, summary)
        writer.writerow((name, task.source(), task.cohort, task.tier, task.family, task.profile,
                         group, description, original_effects(task), NEXT[group][0],
                         *proof_fields(name, summary, arena),
                         next_rule(name, group, summary, arena),
                         history.plan if history.generated else "declined",
                         history.origin if history.generated else "n/a", history.outcome, task.target,
                         task.size, history.original,
                         history.generated if history.generated else "n/a", history.cases,
                         performance(name, summary, arena, extra)))
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=HERE / "evidence.json")
    parser.add_argument("--check", action="store_true", help="reject scorecard drift")
    args = parser.parse_args()
    tasks, work = read_corpus()
    scorecard = render(tasks, work, load(args.evidence))
    output = HERE / "scorecard.csv"
    if args.check:
        require(output.read_text() == scorecard, f"stale scorecard at {output}")
        print(f"Checked {len(tasks)} rows.")
    else:
        output.write_text(scorecard)
        print(f"Wrote {len(tasks)} rows to {output.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
