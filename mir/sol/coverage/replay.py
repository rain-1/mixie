"""Replay the scoped coverage claims and collect evidence for scorecard.py."""

import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RATTLE = ROOT.parent / "rattle"
TOOLS = RATTLE / "antt/target/release"
OUT = ROOT / "out/sol/coverage"
BASE = "f93e15e51625a3184f354fa4a41e021bfde41410"
PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
SIBLINGS = {
    "paths-source": "94330702367b6f06aeb02f5bac6ee2bd646a0234",
    "suffix-rule": "5650478cbaae129857971c679f90dbe8287a82f6",
    "grid-rule": "a92e9ed6371b417a26ae7556a6912283bf7aa960",
}
ARENA_SUFFIX = (
    "nonadjacent", "stair-cost", "take-ends-of-pair", "segment-products", "pair-or-pay",
    "bandwidth-blocks", "broken-bridge", "tilings-with-holes", "decode-digits",
)
ARENA_GRID = ("paths", "delannoy")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def command(*args, **kwargs):
    return subprocess.run(args, cwd=kwargs.pop("cwd", ROOT), text=True, check=True, **kwargs)


def git(*args):
    return command("git", *args, capture_output=True).stdout.strip()


def logged(log, *args, **kwargs):
    with log.open("w") as stream:
        result = subprocess.run(args, cwd=kwargs.pop("cwd", ROOT), text=True,
                                stdout=stream, stderr=subprocess.STDOUT, **kwargs)
    require(result.returncode == 0, f"{args[0]} exited {result.returncode}; see {log}")
    print(f"Passed {log.relative_to(ROOT)}", flush=True)
    return log.read_text()


def load(path):
    return json.loads(path.read_text())


def cache_env(cache):
    return dict(os.environ, ANTT_CACHE_DIR=str(cache))


def check_project(source, cache, log):
    text = logged(log, TOOLS / "antt", "check", "--step-limit", "500000000",
                  "-j", "3", source, env=cache_env(cache))
    require(re.search(r": [1-9]\d* declaration\(s\) admitted, 0 rejected, 0 with holes$", text, re.M),
            f"missing clean surface check in {log}")


def kernel(cache, claims, log):
    """Keep the per-declaration dependency lines from an independent fresh replay."""
    claims = set(claims)
    reports = {}
    verdict = []
    flags = [arg for name in sorted(claims) for arg in ("--show", name)]
    with subprocess.Popen([TOOLS / "antt-core", "--kernel", "both", "--allow-native-ext",
                           "nat,char,string", "-j", "3", *flags, cache],
                          cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True) as process, log.open("w") as stream:
        previous = ""
        for line in process.stdout:
            if line.startswith(("kernel:", "checked:", "passed")):
                verdict.append(line.rstrip())
                stream.write(line)
            if line.startswith("-- it rests on "):
                match = re.match(r'^"([^"]+)"', previous)
                if match and match[1] in claims:
                    name = match[1]
                    reports.setdefault(name, []).append(line.rstrip())
                    stream.write(f"{name} {line}")
            previous = line
        status = process.wait()
        if status:
            stream.write(previous)
    require(status == 0 and {"kernel: new", "kernel: proved"} <= set(verdict) and
            "passed" in verdict, f"missing dual-kernel verdict in {log}")
    require(reports.keys() == claims and all(len(lines) == 1 and
            lines[0].endswith("; axioms: none") for lines in reports.values()),
            f"incomplete or nonempty axiom reports in {log}; missing {sorted(claims - reports.keys())}")
    print(f"Checked {len(claims)} named dependencies in {log.relative_to(ROOT)}", flush=True)


def snapshots(work):
    """Stage each sibling separately with read-only mounts to the shared inputs."""
    for name, revision in SIBLINGS.items():
        area = work / name
        checkout = area / "mixie"
        sol = checkout / "mir/sol"
        sol.mkdir(parents=True)
        require(git("merge-base", BASE, revision) == BASE, f"wrong base for {name}")
        archive = area / "snapshot.tar"
        command("git", "archive", "-o", archive, revision, f"mir/sol/{name}")
        command("tar", "-xf", archive, "-C", checkout)
        archive.unlink()
        (area / "rattle").symlink_to(RATTLE, target_is_directory=True)
        for relative in (".tools", "mir/src", "mir/antt-project.json", "mir/ten", "mir/sol/frontend"):
            (checkout / relative).symlink_to(ROOT / relative)
        args = ["--rattle", ROOT / ".tools/rattle"] if name == "paths-source" else []
        logged(work / f"{name}.log", "python3", "-B", sol / name / "check.py", *args, cwd=checkout)
        if name == "paths-source":
            production, = (checkout / "out/sol/paths-source").glob("production-*")
            require((production / "passed").exists(), "no completed production Paths replay")
            require((production / "paths.verdict.mir").stat().st_size > 0, "missing production MIR")
            logged(work / "paths-reference.log", "python3", "-B",
                   sol / name / "check.py", "--reference", cwd=checkout)
            reference, = (checkout / "out/sol/paths-source").glob("reference-*")
            words = (reference / "reference-words.txt").read_text()
            require(re.search(r"112 ∷ 97 ∷ 116 ∷ 104 ∷ 115 ∷ \[\], false\)", words),
                    "missing reference Words refusal for Paths")


def expressions(value):
    if isinstance(value, list):
        yield value
        for item in value:
            yield from expressions(item)


def summary_evidence(work):
    dp = ROOT / "out/dp"
    exports = {}
    manifest = set()
    for line in (dp / "tasks.jsonl").read_text().splitlines():
        name, tier, proposal = json.loads(line)
        require(name not in manifest, f"duplicate Scheme export {name}")
        manifest.add(name)
        if proposal:
            exports[name] = proposal
    report = load(dp / "report.json")
    require(len(manifest) == 220 and report.keys() == exports.keys() and len(report) == 55,
            "expected the full Scheme export and all 55 fresh summary builds")
    dest = work / "summary"
    dest.mkdir()
    claims = []
    summary = {}
    for name, row in sorted(report.items()):
        proposal = exports[name]
        project = dp / name
        require(load(project / "proposal.json") == proposal, f"stale generated proposal for {name}")
        normalization, _, equations, _, _, _, cases = proposal
        terms = list(expressions([body for _, body in equations]))
        lag = max((x[2] for x in terms if x and x[0] == "call"), default=0)
        lookahead = max((x[1] for x in terms if x and x[0] == "head"), default=-1)
        shared, = [args for kind, args, _ in cases if kind == "shared"]
        require(row["tier_cases"] == len(cases) and row["normalization"] == normalization
                and row["extra"] > 0, f"stale or incomplete summary report for {name}")
        require(all(cases[d["case"]][0] == d["kind"] and
                    cases[d["case"]][2] == d["exact"] != d["native"]
                    for d in row["differences"]), f"invalid word differences for {name}")
        summary[name] = dict(normalization=normalization, equations=len(equations),
                             parameterized=any(len(key) > 1 for key, _ in equations),
                             lag=lag, lookahead=lookahead, slots=row["slots"],
                             tier_cases=len(cases), word_extra=row["extra"],
                             exact_differences=len(row["differences"]),
                             shared_difference=any(d["kind"] == "shared" for d in row["differences"]))
        require(shared, f"missing shared array for {name}")
        check_project(project / "src", dest / "cache", dest / f"{name}.surface.log")
        module = load(project / "antt-project.json")["name"]
        claims.extend(f"{module}.{claim}" for claim in (
            "checked-plan", "dp", "dp64", "supported", "exact", "correct",
            "accelerated", "accelerated64", "no-extra-tests",
        ))
    require(len(set(claims)) == 55 * 9, "summary identifiers collided")
    kernel(dest / "cache", claims, work / "summary.dependencies.txt")
    return summary


def arena_evidence(work):
    dest = ROOT / "out/ten-dp"
    report = load(dest / "report.json")
    names = set(ARENA_SUFFIX + ARENA_GRID)
    observed = report["observed"]
    require(report["status"] == "passed" and report["optimized"] is True and
            observed.keys() == names, "expected a completed full ten-dp run")
    sys.path.insert(0, str(ROOT / "mir/mvp"))
    from ten import table_module

    source = dest / "src/Lib.antt"
    require(source.read_text().startswith(table_module(True)[0]),
            "installed tables or generated fixtures differ from current source")
    module = load(dest / "antt-project.json")["name"]
    needed = {f"{module}.{prefix}-{name}" for prefix in ("source", "exact", "installed") for name in names}
    needed.update(f"Mixer.{lib}.{name}{suffix}" for lib, suffix in (
        ("Ten", ""), ("DPTen", ""), ("TenInputs", "-input"), ("TenExamples", ""),
    ) for name in names)
    claims = report["both_kernels_no_axioms"]
    require(needed <= set(claims) and len(claims) == len(set(claims)),
            "incomplete named arena declarations")
    cache = work / "arena-cache"
    check_project(source.parent, cache, work / "arena.surface.log")
    kernel(cache, claims, work / "arena.dependencies.txt")
    return observed


def negative(work, source, cache):
    project = work / "climbing-mutation"
    config = load(HERE / "antt-project.json")
    config["name"] = "SolCoverageNegative"
    config["mounts"] = {name: str((HERE / path).resolve()) for name, path in config["mounts"].items()}
    (project / "src").mkdir(parents=True)
    (project / "antt-project.json").write_text(json.dumps(config))
    mutant = project / "src/Lib.antt"
    site = "list-ways (y ∷ ys) + list-ways ys"
    text = source.read_text()
    require(text.count(site) == 1, "expected one list recurrence mutation site")
    mutant.write_text(text.replace(site, "list-ways (y ∷ ys) + list-ways (y ∷ ys)"))
    result = subprocess.run([TOOLS / "antt", "check", mutant], cwd=ROOT, text=True,
                            capture_output=True, env=cache_env(cache))
    output = result.stdout + result.stderr
    (work / "climbing-mutation.log").write_text(output)
    require(result.returncode == 1 and
            re.findall(r"TypeMismatch: in `([^`]+)`", output) == ["climbing-length"] and
            ", 1 rejected, 0 with holes;" in output, "expected just the false climbing length law to fail")


def extra_evidence(work):
    stairs = ROOT / "out/stairs"
    rows = (stairs / "result.txt").read_text()
    require("Native checks against independent binomial counts passed." in rows,
            "missing completed Climbing Stairs work report")
    # The checked local equality names the shared length and its two counts.
    answer, before, after = 1597, 9580, 20
    cache = work / "extra-cache"
    check_project(HERE / "src", cache, work / "climbing.surface.log")
    check_project(stairs / "execution/src", cache, work / "stairs.surface.log")
    check_project(ROOT / "mir/sol/frog-spec/src", cache, work / "frog.surface.log")
    check_project(ROOT / "mir/sol/pass-tests/src", cache, work / "composition.surface.log")
    claims = (
        "SolCoverage.climbing-length", "SolCoverage.climbing-shared-work",
        "Execution.StairDemo.recognized",
        "Execution.StairDemo.result", "Execution.StairDemo.counting", "Execution.StairDemo.linked",
        "Mixer.StairResult.correct", "Mixer.StairSpec.exact", "Mixer.StairSpec.strict",
        "FrogSpec.Energy.optimal", "FrogSpec.Energy.scheme-gap",
        "SolPassTests.accepted", "SolPassTests.final-table", "SolPassTests.agreement",
    )
    kernel(cache, claims, work / "extra.dependencies.txt")
    negative(work, HERE / "src/Lib.antt", cache)
    logged(work / "frog-spec.log", "bash", ROOT / "mir/sol/frog-spec/replay.sh")
    logged(work / "composition.log", "python3", "-B", ROOT / "mir/sol/pass-tests/check.py")
    output = logged(work / "frog-oracle.log", "python3", "-B", ROOT / "mir/sol/frog-oracle/check.py")
    frog = json.loads(output)
    require(frog["arena_mismatches"] == 0 and frog["exhaustive_mutant_mismatches"] > 0,
            "invalid frog oracle report")
    return {
        "climbing": {"n": 16, "answer": answer, "source_transitions": before, "target_transitions": after},
        "frog-energy": {key: frog[key] for key in
                        ("exhaustive_cases", "example_cases", "u64_cases", "exhaustive_mutant_mismatches")},
    }


def collect(work):
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        siblings = executor.submit(snapshots, work)
        summary = executor.submit(summary_evidence, work)
        arena = executor.submit(arena_evidence, work)
        extra = executor.submit(extra_evidence, work)
        payload = dict(base=BASE, rattle=PIN, siblings=SIBLINGS,
                       summary=summary.result(), arena=arena.result(), extra=extra.result())
        siblings.result()
    preflight()
    path = work / "evidence.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(f"Coverage evidence written to {path.relative_to(ROOT)}", flush=True)


def base_changed():
    return git("diff", "--name-only", BASE, "--", ".", ":(exclude)mir/sol/coverage")


def historical_replay(work, args):
    """Run the historical evidence checks without mixing in newer proof inputs."""
    checkout = work / "mixie"
    command("git", "clone", "--quiet", "--shared", "--no-checkout", ROOT, checkout)
    command("git", "checkout", "--quiet", "--detach", BASE, cwd=checkout)
    (work / "rattle").symlink_to(RATTLE, target_is_directory=True)
    (checkout / ".tools").symlink_to(ROOT / ".tools", target_is_directory=True)
    project = checkout / "mir/sol/coverage"
    shutil.copytree(HERE, project, ignore=shutil.ignore_patterns("__pycache__"))
    # The inner preflight still checks every non-coverage file against BASE.
    require(not git("-C", checkout, "diff", "--name-only", BASE, "--", ".",
                    ":(exclude)mir/sol/coverage"), "unable to reproduce the pinned checkout")
    mode = "--siblings-only" if args.siblings_only else "--prepare"
    command(sys.executable, "-B", project / "replay.py", mode, cwd=checkout)
    if not args.siblings_only:
        evidence, = (checkout / "out/sol/coverage").glob("replay-*/evidence.json")
        shutil.copyfile(evidence, work / "evidence.json")
        print(f"Coverage evidence written to {work.relative_to(ROOT)}/evidence.json", flush=True)


def preflight():
    require(git("-C", RATTLE, "rev-parse", "HEAD") == PIN and
            not git("-C", RATTLE, "status", "--porcelain"), "expected clean pinned Rattle")
    require(not base_changed(), "inputs differ from the historical base, rerun with --prepare")
    require(all(os.access(TOOLS / name, os.X_OK) for name in ("antt", "antt-core")),
            "missing pinned AnTT tools")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--siblings-only", action="store_true", help="replay just the three sibling projects")
    parser.add_argument("--prepare", action="store_true",
                        help="also build the complete ten-dp, summary and stairs prerequisites")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="replay-", dir=OUT))
    print(f"Evidence run {work.relative_to(ROOT)}", flush=True)
    if (args.prepare or args.siblings_only) and base_changed():
        historical_replay(work, args)
        return
    preflight()
    if args.siblings_only:
        snapshots(work)
        return
    if args.prepare:
        env = dict(os.environ, PATH=f"{TOOLS}{os.pathsep}{os.environ['PATH']}")
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            prerequisites = (
                ("ten-dp", ("make", "-C", "mir", "ten-dp", "CASE=")),
                ("scheme-dp", ("make", "-C", "mir", "dp", "CHALLENGE=")),
                ("stairs", ("make", "-C", "mir", "stairs")),
            )
            futures = [executor.submit(logged, work / f"{name}.build.log", *cmd, env=env)
                       for name, cmd in prerequisites]
            for future in futures:
                future.result()
    collect(work)


if __name__ == "__main__":
    main()
