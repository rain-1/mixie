"""Cross-check the same input terms with stock AnTT, independently of residual code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
OUT = HERE.parent/"out/mini-antt"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def command(*args, cache, failure=False):
    run = subprocess.run(args, text=True, capture_output=True, timeout=180,
                         env=dict(os.environ, ANTT_CACHE_DIR=str(cache)))
    if run.returncode != int(failure):
        raise RuntimeError(f"{args[:4]} returned {run.returncode}\n{(run.stderr+run.stdout)[:2000]}")
    return run


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def proof(name, n, expected):
    return f"""
pub answer-{name}-{n} : (i : 𝕀) → ℕ [ i = 0 ↦ {name} {n} | i = 1 ↦ {expected} ]
answer-{name}-{n} = λ i. {expected}
"""


def test(work, timing):
    (work/"src").mkdir()
    (work/"antt-project.json").write_text(json.dumps(
        {"name": "Mini", "native-extensions": ["nat"]}))
    source = work/"src/Lib.antt"
    cache = work/"cache"
    terms = (HERE/"Prelude.antt").read_text() + (OUT/"terms.antt").read_text()
    answers = [line.split() for line in (OUT/"answers.tsv").read_text().splitlines()]
    names = ["Mini.answer-" + name + "-" + n for name, n, _ in answers]
    require(len(names) == len(set(names)) == 68, "incomplete answers")
    source.write_text(terms + "".join(proof(*row) for row in answers))
    (OUT/"checked.antt").write_text(source.read_text())
    command("antt", "check", "-j", "1", source.parent, cache=cache)
    flags = [x for name in names for x in ("--show", name)]
    audit = command("antt-core", "--kernel", "both", "--allow-native-ext", "nat",
                    "-j", "1", *flags, cache, cache=cache).stdout
    deps = [r for r in audit.splitlines() if r.startswith("-- it rests on ")]
    require(audit.rstrip().endswith("passed") and len(deps) == len(names)
            and all(r.endswith("; axioms: none") for r in deps), "incomplete audit")
    (OUT/"audit.txt").write_text(audit)
    print(f"PASS {len(names)} equations with both AnTT kernels, no axioms", flush=True)

    def rejected(text, label):
        source.write_text(text)
        r = command("antt", "check", "--no-cache", source, cache=cache, failure=True)
        require(f"in `{label}`" in r.stdout + r.stderr, (r.stderr + r.stdout)[:600])
        print(f"PASS rejected {label}", flush=True)

    rejected(terms + proof("walk", "0", "43"), "answer-walk-0")
    rejected(terms + "\nabbrev wrong : Vec ℕ 1\nwrong = empty ℕ\n", "wrong")
    probes = [(name, n, expected) for name, n, expected in answers if n in ("64", "1024", "4096")]
    source.write_text(terms + "".join(
        f"\nabbrev pub probe-{name}-{n} : ℕ\nprobe-{name}-{n} = {name} {n}\n"
        for name, n, _ in probes))
    results = dict(terms=digest(OUT/"terms.antt"), equations=digest(OUT/"checked.antt"),
                   tools={t: digest(Path(shutil.which(t))) for t in ("antt", "antt-core")},
                   cases=len(names), probes={})
    if timing:
        results["timer"] = digest(timing)
    for name, n, expected in probes:
        label = f"{name}-{n}"
        args = ["nf", "-j", "1", source, "probe-"+label]
        value = command("antt", *args, cache=cache).stdout.strip()
        require(value == expected, f"nf disagrees on {label}: {value}")
        record = {"value": int(value)}
        if timing:
            run = command(timing, *args, cache=cache)
            require(run.stdout.strip() == expected, "diagnostic output changed")
            samples = [line.split() for line in run.stderr.splitlines() if line.startswith("MINI-NF ")]
            require(len(samples) == 11 and all(s[2:] == [expected] for s in samples),
                    f"unexpected normalizations for {label}: {run.stderr[:500]}")
            times = [int(s[1]) for s in samples]
            record.update(ns=times, warm_median_ns=statistics.median(times[1:]))
        results["probes"][label] = record
    print(f"PASS {len(probes)} stock normal forms")
    (OUT/("rust.json" if timing else "stock.json")).write_text(json.dumps(results, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timer", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        test(Path(work), args.timer.resolve() if args.timer else None)
