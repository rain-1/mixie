#!/usr/bin/env python3
"""Profile the two-word MIR agreement proof using isolated cold caches."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[4]
WORKLOAD = ROOT / "mir/sol/checker-proof"
CLAIMS = ("agreement", "success-iff", "refusal-on-false", "unsigned-agreement")


def run(env, *args):
    start = time.perf_counter()
    result = subprocess.run(args, env=env, text=True, capture_output=True)
    elapsed = (time.perf_counter() - start) * 1000
    if result.returncode:
        raise SystemExit(f"{' '.join(map(str, args))}\n{result.stderr}\n{result.stdout}")
    return elapsed, result.stdout


def replace(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise SystemExit(f"Expected exactly one occurrence of {old!r} in {path}")
    path.write_text(source.replace(old, new))


def prepare(directory, library, narrow):
    library_copy = directory / "lib"
    shutil.copytree(library, library_copy)
    shutil.copytree(WORKLOAD / "src", directory / "src")
    project = json.loads((WORKLOAD / "antt-project.json").read_text())
    project["mounts"] = {"std": str(library_copy), "native": str(library_copy / "native")}
    (directory / "antt-project.json").write_text(json.dumps(project))
    if narrow:
        replace(library_copy / "src/List.antt", "\nmod Defs\n", "\npub mod Defs\n")
        replace(directory / "src/Lib.antt", "from std.List use", "from std.List.Defs use")


def measure(antt, core, directory, cache, verify_claims):
    env = dict(os.environ, ANTT_CACHE_DIR=str(cache), TERM="dumb")
    source = directory / "src"
    cold, report = run(env, antt, "report", source / "Lib.antt")
    report = json.loads(report)
    if report["verdict"] != "accepted" or report["reused_declarations"]:
        raise SystemExit("Expected fresh acceptance of every proof declaration")
    declarations = report["declarations"]
    if not set(CLAIMS).issubset({decl["name"] for decl in declarations}):
        raise SystemExit("Expected all four agreement claims in the report")
    if any(not decl["kernel_checked"] or decl["reused"] for decl in declarations):
        raise SystemExit("Expected a fresh kernel check of every declaration")

    # The file report writes imported modules. Materialize Lib's module artifact
    # for standalone replay with the same cache and without timing it as replay.
    materialize, _ = run(env, antt, "check", "-j", "1", source)
    metrics = {
        "cold report ms": cold,
        "Lib elaboration ms": report["counters"]["elab_micros"] / 1000,
        "Lib kernel ms": report["counters"]["kernel_micros"] / 1000,
        "Lib kernel steps": report["counters"]["kernel_steps"],
        "artifact materialization ms": materialize,
        "module artifacts": len(list(cache.rglob("*.oantt"))),
    }
    for kernel in ("proved", "new"):
        elapsed, output = run(env, core, "-j", "1", "--kernel", kernel,
                              "--allow-native-ext", "nat", cache)
        metrics[f"{kernel} replay ms"] = elapsed
        metrics[f"{kernel} replay items"] = int(re.search(r"^checked: (\d+) items", output, re.M)[1])

    if verify_claims:
        flags = [arg for claim in CLAIMS for arg in ("--show", f"SolCheckerProof.{claim}")]
        _, output = run(env, core, "-j", "1", "--kernel", "both",
                        "--allow-native-ext", "nat", *flags, cache)
        for claim in CLAIMS:
            pattern = rf'^"SolCheckerProof\.{claim}" : .*\n-- it rests on .*; axioms: none$'
            if not re.search(pattern, output, re.M):
                raise SystemExit(f"Missing axiom-free dual-kernel replay of {claim}")

    hashes = {
        decl["name"]: (decl["kernel"]["interface_hash"], decl["kernel"]["body_hash"])
        for decl in declarations
    }
    per_decl = {decl["name"]: decl["steps"]["kernel"] for decl in declarations}
    return metrics, hashes, per_decl


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3, help="cold samples per variant")
    parser.add_argument("--antt-root", type=Path, default=ROOT.parent / "rattle/antt")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    rattle = args.antt_root.resolve()
    antt = rattle / "target/release/antt"
    core = rattle / "target/release/antt-core"
    print(run(os.environ, antt, "--version")[1].strip(), flush=True)
    samples = {"baseline": [], "narrow": []}
    expected_hashes = None
    with tempfile.TemporaryDirectory(prefix="mixie-antt-profile-") as temp:
        work = Path(temp)
        for variant in samples:
            prepare(work / variant, rattle / "lib", variant == "narrow")
        for index in range(args.runs):
            order = tuple(samples) if index % 2 == 0 else tuple(reversed(samples))
            for variant in order:
                metrics, hashes, steps = measure(
                    antt, core, work / variant, work / f"{variant}-{index}", index == 0,
                )
                if expected_hashes is None:
                    expected_hashes = hashes
                    print(f"Lib kernel steps by declaration: {steps}", flush=True)
                if hashes != expected_hashes:
                    raise SystemExit("The compiled proof interface or body hashes changed")
                samples[variant].append(metrics)
                print(f"{variant} sample {index + 1}: {json.dumps(metrics, sort_keys=True)}",
                      flush=True)
    print("Medians")
    for metric in samples["baseline"][0]:
        medians = [statistics.median(sample[metric] for sample in samples[variant])
                   for variant in samples]
        print(f"{metric:30s} baseline {medians[0]:10.2f}  narrow {medians[1]:10.2f}")
    print("Both kernels accepted all four axiom-free claims in both variants. "
          "All Lib interface and body hashes matched.")


if __name__ == "__main__":
    main()
