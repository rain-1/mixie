"""Measure paired stock and staged builds of the same proof workload.

Each measured process prepares sources, checks the entire project, and replays
the result in both kernels. Cold means empty application caches, independent of
the OS page cache. Warm trials immediately follow the cold pair, at the same
source paths, with newly generated sources and fresh processes. Shared fixtures
from proofs/test.ss are prerequisites and their generation is outside the timer.
RSS is the larger of Python's and its largest child's Linux high water marks,
in KiB. It is not the peak combined resident memory of the process tree.
"""
import argparse
import json
from hashlib import sha256
import math
from pathlib import Path
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

import laws
import workload

MODES = ("stock", "staged")
CLIENTS = ("Chunk", "Header", "Pair", "Size")
DEFINITIONS = {"decode", "lane-0", "lane-1", "size"}


def cpu_seconds(who):
    usage = resource.getrusage(who)
    return usage.ru_utime + usage.ru_stime


PHASES = ("cold", "warm", "decode-edit", "size-edit")
MISSES = {"cold": DEFINITIONS, "warm": set(), "decode-edit": {"decode", "lane-0", "lane-1"},
          "size-edit": {"size"}}


def digest(text):
    return sha256(text.encode()).hexdigest()


def trial(work, mode, cache, store, phase):
    start = time.perf_counter()
    cpu_start = cpu_seconds(resource.RUSAGE_SELF) + cpu_seconds(resource.RUSAGE_CHILDREN)
    claims, definitions, answers = workload.prepare_work(work, mode, store, phase=phase)
    check = laws.command(cache, "antt", "check", "-j", "1", work / "src")
    audit = laws.audit(cache, claims)
    cpu = cpu_seconds(resource.RUSAGE_SELF) + cpu_seconds(resource.RUSAGE_CHILDREN) - cpu_start
    wall = time.perf_counter() - start
    rss = max(resource.getrusage(who).ru_maxrss
              for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
    statements = {
        f"Clients.{client}.{line.split()[1]}": line
        for client in CLIENTS
        for line in (work / "src" / f"{client}.antt").read_text().splitlines()
        if line.startswith("pub ")
    }
    # The full transcripts contain unfolded terms and scratch paths. Retain
    # the exact named audit set and the cache summary after live validation.
    lines = audit.splitlines()
    audited = sorted(lines[i-1].split('"')[1] for i, line in enumerate(lines)
                     if line.startswith("-- it rests on ") and line.endswith("; axioms: none"))
    summary, = [line.split("library `Clients`: ")[1]
                for line in (check.stdout + check.stderr).splitlines()
                if "library `Clients`: " in line]
    inputs = "".join(line for client in CLIENTS
                     for line in (work / "src" / f"{client}.antt").read_text().splitlines()
                     if line.startswith("input-"))
    return dict(cpu_seconds=cpu, wall_seconds=wall, rss_kib=rss, statements=statements,
                claims=audited, definitions=definitions, answers=answers,
                kernels=["new", "proved"], inputs=digest(inputs),
                source=digest((work / "instrtable/src/Bytes.antt").read_text()),
                cache_summary=summary)


def validate(data):
    rows = data["rows"]
    rounds = data["rounds"]
    if data["version"] != 1 or rounds < 1:
        raise ValueError("invalid report header")
    expected = [(i, phase, mode)
                for i in range(1, rounds + 1)
                for phase in PHASES
                for mode in (MODES if i % 2 else MODES[::-1])]
    if [(r["round"], r["phase"], r["mode"]) for r in rows] != expected:
        raise ValueError("invalid pairing or order")
    statements = rows[0]["statements"]
    answers = rows[0]["answers"]
    if len(statements) != 48 or answers != workload.expected(workload.windows()):
        raise ValueError("incomplete workload")
    for row in rows:
        mode = row["mode"]
        if row["statements"] != statements or row["answers"] != answers:
            raise ValueError("client statements or answers changed")
        claims = set(statements) | (set(laws.CLAIMS) if mode == "staged" else set())
        if sorted(row["claims"]) != sorted(claims):
            raise ValueError("incorrect claim manifest")
        if row["kernels"] != ["new", "proved"] or row["inputs"] != rows[0]["inputs"]:
            raise ValueError("kernel selection or input vectors changed")
        if row["source"] != digest(workload.byte_source(row["phase"])):
            raise ValueError("unexpected dependency or edit")
        log = row["cache_summary"]
        cached_modules = 5 if mode == "stock" else 7
        cache_summary = f"{cached_modules} unchanged, loaded from the cache"
        if row["phase"] == "warm":
            if cache_summary not in log or "45 loaded from the cache" not in log:
                raise ValueError("warm AnTT check did not reuse the full elaboration cache")
        elif row["phase"] == "cold" and ("45 elaborated" not in log or "loaded from the cache" in log):
            raise ValueError("cold AnTT check did not start with an empty elaboration cache")
        report = row["definitions"]
        if mode == "stock":
            if report:
                raise ValueError("stock run unexpectedly used staged definitions")
        else:
            misses = MISSES[row["phase"]]
            if set(report) != DEFINITIONS:
                raise ValueError("incomplete definition report")
            for name, info in report.items():
                target = "miss" if name in misses else "hit"
                if info["status"] != target or (target == "hit" and info["compile_ns"]):
                    raise ValueError(f"{name} expected {target}, got {info}")
        for key in ("cpu_seconds", "wall_seconds", "rss_kib"):
            if not math.isfinite(row[key]) or row[key] <= 0:
                raise ValueError(f"invalid {key}")


def summarize(data):
    validate(data)
    rows = data["rows"]
    for metric in ("cpu_seconds", "wall_seconds", "rss_kib"):
        deltas = {}
        for phase in PHASES:
            pairs = [
                {r["mode"]: r[metric] for r in rows if r["round"] == i and r["phase"] == phase}
                for i in range(1, data["rounds"] + 1)
            ]
            ratio = statistics.median(p["staged"] / p["stock"] for p in pairs)
            deltas[phase] = statistics.median(p["staged"] - p["stock"] for p in pairs)
            print(f"{phase} {metric}: median paired staged/stock {ratio:.4f}, "
                  f"range {min(p['staged']/p['stock'] for p in pairs):.4f} to "
                  f"{max(p['staged']/p['stock'] for p in pairs):.4f}")
        if metric != "rss_kib":
            cold, warm = deltas["cold"], deltas["warm"]
            if cold <= 0:
                print(f"{metric}: staged breaks even on the cold run")
            elif warm < 0:
                print(f"{metric}: break-even after {math.ceil(cold / -warm)} warm runs")
            else:
                print(f"{metric}: no break-even at observed medians")


def run(rounds, scratch):
    rows = []
    for i in range(1, rounds + 1):
        for phase in PHASES:
            for mode in (MODES if i % 2 else MODES[::-1]):
                base = scratch / str(i) / mode
                work = base / "work"
                if phase != "cold":
                    shutil.rmtree(work)
                work.mkdir(parents=True)
                result = subprocess.run(
                    [sys.executable, "-B", __file__, "--trial", str(work), mode,
                     str(base / "cache"), str(base / "store"), phase],
                    text=True, stdout=subprocess.PIPE, check=True,
                )
                rows.append(dict(round=i, phase=phase, mode=mode, **json.loads(result.stdout)))
                print(f"Finished round {i} {phase} {mode}", flush=True)
    return dict(version=1, rounds=rounds, methodology=__doc__, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--trial", nargs=5, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.trial:
        work, mode, cache, store, phase = args.trial
        print(json.dumps(trial(Path(work), mode, Path(cache), Path(store), phase)))
    elif args.report:
        summarize(json.loads(args.report.read_text()))
    else:
        if args.rounds < 1:
            parser.error("--rounds must be positive")
        laws.OUT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=laws.OUT) as directory:
            data = run(args.rounds, Path(directory))
        summarize(data)
        path = laws.OUT / "client-bench.json"
        path.write_text(json.dumps(data, indent=2) + "\n")
        print(path)


if __name__ == "__main__":
    main()
