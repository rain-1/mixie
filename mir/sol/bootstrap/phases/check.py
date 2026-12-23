#!/usr/bin/env python3
"""Measure A/A variation for AnTT surface checking and artifact replay on Linux."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[4]
WORKLOAD = ROOT / "mir/sol/checker-proof"
CLAIMS = {"agreement", "success-iff", "refusal-on-false", "unsigned-agreement"}


def measured(env, *args):
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        start = time.perf_counter_ns()
        process = subprocess.Popen(args, env=env, stdout=output, stderr=errors)
        _, status, usage = os.wait4(process.pid, 0)
        wall_ms = (time.perf_counter_ns() - start) / 1e6
        process.returncode = os.waitstatus_to_exitcode(status)
        output.seek(0)
        stdout = output.read().decode()
        if process.returncode:
            errors.seek(0)
            raise SystemExit(f"{args}: exit {process.returncode}\n{errors.read().decode()}\n{stdout}")
    return {"wall_ms": wall_ms, "peak_rss_kib": usage.ru_maxrss}, stdout


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest(work):
    return {str(path.relative_to(work)): digest(path)
            for path in sorted(work.rglob("*")) if path.is_file()}


def dependency_counts(report):
    return {
        "dependency_modules": len(report["modules"]),
        "dependency_modules_from_cache": sum(
            module["origin"] == "loaded from the cache" for module in report["modules"]
        ),
    }


def dependency_probe(work, cache, expected_modules):
    cache.mkdir()
    env = dict(os.environ, ANTT_CACHE_DIR=str(cache), TERM="dumb")
    results = {}
    for state in ("cold", "warm"):
        metrics, raw = measured(env, work / "antt", "report", work / "probe/src/Lib.antt")
        report = json.loads(raw)
        metrics.update(dependency_counts(report))
        if (report["verdict"] != "accepted" or report["declarations"]
                or metrics["dependency_modules"] != expected_modules):
            raise SystemExit("Import-only probe did not reproduce the proof's dependency count")
        expected_cached = 0 if state == "cold" else expected_modules
        if metrics["dependency_modules_from_cache"] != expected_cached:
            raise SystemExit(f"Unexpected dependency cache state in {state} import-only probe")
        results[f"dependencies_{state}"] = metrics
    return results


def surface(env, antt, source, cold):
    metrics, raw = measured(env, antt, "report", source / "Lib.antt")
    report = json.loads(raw)
    if report["verdict"] != "accepted":
        raise SystemExit(f"Unexpected surface verdict: {report['verdict']}")
    declarations = report["declarations"]
    if not CLAIMS <= {decl["name"] for decl in declarations}:
        raise SystemExit("Missing agreement claims")
    if cold and any(decl["reused"] or not decl["kernel_checked"] for decl in declarations):
        raise SystemExit("Cold surface report did not freshly check every declaration")
    if not cold and not report["reused_declarations"]:
        raise SystemExit("Warm surface report did not reuse declarations")
    metrics.update(report["counters"])
    metrics["reused_declarations"] = report["reused_declarations"]
    metrics.update(dependency_counts(report))
    hashes = {decl["name"]: [decl["kernel"]["interface_hash"], decl["kernel"]["body_hash"]]
              for decl in declarations}
    return metrics, hashes


def sample(work, cache, artifact_fingerprint):
    antt = work / "antt"
    core = work / "antt-core"
    source = work / "src"
    env = dict(os.environ, ANTT_CACHE_DIR=str(cache), TERM="dumb")
    cache.mkdir()
    cold, hashes = surface(env, antt, source, cold=True)
    warm, warm_hashes = surface(env, antt, source, cold=False)
    if warm_hashes != hashes:
        raise SystemExit("Cold and warm proof hashes differ")
    materialize, _ = measured(env, antt, "check", "-j", "1", source)
    artifacts = sorted(p for p in cache.rglob("*.oantt") if not p.name.endswith(".decls.oantt"))
    if not artifacts:
        raise SystemExit("No module artifacts to inspect")
    fingerprint = {str(p.relative_to(cache)): digest(p) for p in artifacts}
    if artifact_fingerprint is not None and fingerprint != artifact_fingerprint:
        raise SystemExit("Artifact inputs changed between identical trials")
    decode, _ = measured(env, antt, "print", "--json", "-j", "1", *artifacts)
    result = {"surface_cold": cold, "surface_warm": warm,
              "materialize": materialize, "artifact_inspection": decode}
    for kernel in ("proved", "new"):
        flags = [arg for claim in sorted(CLAIMS) for arg in ("--show", f"SolCheckerProof.{claim}")]
        replay, output = measured(env, core, "-j", "1", "--kernel", kernel,
                                  "--allow-native-ext", "nat", *flags, cache)
        match = re.search(r"^checked: (\d+) items$", output, re.M)
        if not match:
            raise SystemExit(f"Missing replay item count:\n{output}")
        for claim in CLAIMS:
            pattern = rf'^"SolCheckerProof\.{claim}" : .*\n-- it rests on .*; axioms: none$'
            if not re.search(pattern, output, re.M):
                raise SystemExit(f"Missing axiom-free replay of {claim} with {kernel}")
        result[f"replay_{kernel}"] = dict(replay, checked_items=int(match[1]))
    probe_cache = cache.with_name(f"{cache.name}-probe")
    result.update(dependency_probe(work, probe_cache, cold["dependency_modules"]))
    shutil.rmtree(probe_cache)
    return result, hashes, fingerprint


def summarize(pairs):
    summary = {}
    for phase, metrics in pairs[0]["A"].items():
        summary[phase] = {}
        for metric in metrics:
            values = [[pair[arm][phase][metric] for pair in pairs] for arm in ("A", "B")]
            differences = [abs(a - b) for a, b in zip(*values)]
            summary[phase][metric] = {
                arm: {"median": statistics.median(items), "min": min(items), "max": max(items)}
                for arm, items in zip(("A", "B"), values)
            }
            summary[phase][metric]["paired_absolute_difference"] = {
                "median": statistics.median(differences), "max": max(differences),
            }
    return summary


def emit(kind, **fields):
    print(json.dumps({"kind": kind, **fields}, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--antt-root", type=Path, default=ROOT.parent / "rattle/antt")
    args = parser.parse_args()
    if args.pairs < 2:
        parser.error("--pairs must be at least 2 to alternate order")

    with tempfile.TemporaryDirectory(prefix="mixie-antt-phases-") as tmp:
        base = Path(tmp).resolve()
        work = base / "inputs"
        shutil.copytree(args.antt_root / "lib", work / "lib")
        shutil.copytree(WORKLOAD / "src", work / "src")
        for binary in ("antt", "antt-core"):
            shutil.copy2(args.antt_root / "target/release" / binary, work / binary)
        project = json.loads((WORKLOAD / "antt-project.json").read_text())
        project["mounts"] = {"std": "lib", "native": "lib/native"}
        (work / "antt-project.json").write_text(json.dumps(project))
        probe = work / "probe"
        shutil.copytree(work / "src", probe / "src")
        probe_project = dict(project, mounts={"std": "../lib", "native": "../lib/native"})
        (probe / "antt-project.json").write_text(json.dumps(probe_project))
        lib = probe / "src/Lib.antt"
        header, marker, _ = lib.read_text().partition("\npub data Outcome ")
        if not marker:
            raise SystemExit("Cannot locate the checker proof's import header")
        lib.write_text(header)
        inputs = manifest(work)
        _, version = measured(os.environ, work / "antt", "--version")
        emit("inputs", antt_version=version.strip(), host=platform.platform(), workers=1,
             pairs=args.pairs, sha256=inputs)
        pairs = []
        expected_hashes = None
        artifacts = None
        for index in range(args.pairs):
            order = ("A", "B") if index % 2 == 0 else ("B", "A")
            pair = {}
            for arm in order:
                cache = base / f"cache-{arm}-{index + 1}"
                result, hashes, artifacts = sample(work, cache, artifacts)
                if expected_hashes is not None and hashes != expected_hashes:
                    raise SystemExit("Proof hashes changed between identical trials")
                expected_hashes = hashes
                pair[arm] = result
                emit("sample", pair=index + 1, arm=arm, order=order, phases=result)
                shutil.rmtree(cache)
            pairs.append(pair)
        if manifest(work) != inputs:
            raise SystemExit("Benchmark input snapshot changed")
        emit("summary", phases=summarize(pairs), artifact_sha256=artifacts,
             proof_hashes=expected_hashes)


if __name__ == "__main__":
    main()
