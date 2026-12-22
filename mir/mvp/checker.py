"""Paired timings of native antt-core rechecking the same proof objects."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out/mvp"


def main(rounds):
    binaries = [ROOT / "out/direct" / name for name in ("stock", "antt-core")]
    digests = [hashlib.sha256(path.read_bytes()).hexdigest() for path in binaries]
    if digests[0] == digests[1]:
        raise RuntimeError("identical binaries")
    OUT.mkdir(parents=True, exist_ok=True)
    samples = [[], []]
    counts = set()
    with tempfile.TemporaryDirectory() as cache:
        subprocess.run(["antt", "check", "src"], cwd=ROOT / "mir",
                       env=dict(os.environ, ANTT_CACHE_DIR=cache), check=True)
        for i in range(rounds + 1):
            for j in ([0, 1] if i % 2 == 0 else [1, 0]):
                start = time.perf_counter()
                p = subprocess.run([binaries[j], "--kernel", "proved", "--allow-native-ext",
                                    "nat,char,string", "-j", "1", cache], text=True,
                                   check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                elapsed = time.perf_counter() - start
                match = re.search(r"^checked: ([1-9]\d*) items", p.stdout, re.M)
                if not match or "passed" not in p.stdout:
                    raise RuntimeError(p.stdout[-800:])
                counts.add(int(match[1]))
                if i:
                    samples[j].append(elapsed)
                print(i or "warmup", binaries[j].name, match[1], f"{elapsed:.3f}s", flush=True)
    if len(counts) != 1:
        raise RuntimeError("different proof counts")
    medians = list(map(statistics.median, samples))
    result = dict(items=counts.pop(), binaries=list(map(str, binaries)), sha256=digests,
                  seconds=samples, medians=medians, speedup=medians[0] / medians[1])
    (OUT / "checker.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Checker median stock {medians[0]:.3f}s, specialized {medians[1]:.3f}s, "
          f"{result['speedup']:.3f}x")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=4)
    main(parser.parse_args().rounds)
