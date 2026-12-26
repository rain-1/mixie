"""Run the frozen Producer7 sharing experiment using existing stock binaries."""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "checked5"))
from specialize import CORE, IMPORTS, PROJECT, definitions, setup

CLAIMS = ("normalize", "advance", "simulation", "producer-law", "lift-row", "preserve",
          "specialization", "trace-stable", "trace-entry", "successful-specialization")
ORIGINAL = "    on-success (ltb (r y + r z) 18446744073709551616) (p (pc + 1) (put r x (r y + r z)))"
SHARED = """    let sum = r y + r z in
    on-success (ltb sum 18446744073709551616) (p (pc + 1) (put r x sum))"""


def emit(**row):
    print(json.dumps(row, sort_keys=True), flush=True)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def measure(command, env, work, stage, timed=True):
    metric = work / "metrics"
    prefix = ["/usr/bin/time", "-o", str(metric), "-f", "%e %U %S %M"] if timed else []
    result = subprocess.run(prefix + command, env=env, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"{command}: {result.stdout}\n{result.stderr}")
    output = (result.stdout + result.stderr).replace(str(work), "<work>")
    if timed:
        wall, user, system, rss = metric.read_text().split()
        emit(stage=stage, wall_s=float(wall), user_s=float(user), system_s=float(system),
             rss_kib=int(rss), output_sha256=sha(output.encode()))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diagnostic", type=Path)
    args = parser.parse_args()
    stock = (BASE / "producer7/Simulation.antt").read_text()
    if stock.count(ORIGINAL) != 1:
        raise ValueError("Producer7 addition case changed")
    candidate = stock.replace(ORIGINAL, SHARED)
    if os.sched_getaffinity(0) != {0}:
        raise ValueError("run pinned to CPU 0")
    emit(stage="protocol", affinity=[0], source_hashes=[sha(s.encode()) for s in (stock, candidate)],
         binaries={name: sha(Path(shutil.which(name)).read_bytes()) for name in ("antt", "antt-core")})
    flags = [value for claim in CLAIMS for value in ("--show", f"{PROJECT}.{claim}")]
    verified = {}
    orders = [("stock-a", "candidate", "stock-b")] if args.diagnostic else itertools.permutations(
        ("stock-a", "stock-b", "candidate"))
    for pair, order in enumerate(orders):
        for arm in order:
            emit(stage="arm", pair=pair, arm=arm)
            with tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                text = candidate if arm == "candidate" else stock
                source, cache, env = setup(work, definitions() + [text])
                source.write_text(IMPORTS + source.read_text())
                measure(["antt", "check", "-j", "1", str(source.parent)], env, work, "setup")
                for mode in ("proved", "both"):
                    report = measure([*CORE, mode, "-j", "1", *flags, str(cache)], env, work, mode,
                                     timed=(mode == "proved"))
                    lines = [line for line in report.splitlines() if line.startswith("-- it rests on ")]
                    if len(lines) != len(CLAIMS) or not all(line.endswith("; axioms: none") for line in lines):
                        raise ValueError("missing or nonempty kernel audit")
                    private_body = chr(34) + PROJECT + ".successors" + chr(34) + " = "
                    public = "\n".join(line for line in report.splitlines()
                                       if not line.startswith(private_body))
                    if verified.setdefault(mode, public) != public:
                        raise ValueError(f"{mode} public report changed")
                    emit(stage="audit", mode=mode, claims=len(lines), fingerprint=sha(public.encode()))
                if args.diagnostic and arm != "stock-b":
                    core = work / "standalone.core.antt"
                    with core.open("w") as stream:
                        subprocess.run(["antt", "print", "--standalone", str(source)],
                                       env=env, stdout=stream, check=True)
                    report = measure(["antt", "check", "--timings", "--allow-native-ext", "nat",
                                      str(core)], env, work, "diagnostic", timed=False)
                    args.diagnostic.mkdir(parents=True, exist_ok=True)
                    (args.diagnostic / f"{arm}.txt").write_text(report)


if __name__ == "__main__":
    main()
