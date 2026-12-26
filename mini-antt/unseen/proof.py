"""Replay every sealed raw answer against the checked input in stock AnTT."""
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cross import HERE, OUT, command, proof, require


def replay(work, source_text, claims):
    stdlib = Path(os.environ.get("MINI_ANTT_ROOT", Path(shutil.which("antt")).resolve().parents[2])) / "lib"
    require((stdlib / "antt-project.json").is_file(), f"stock library missing at {stdlib}")
    (work / "antt-project.json").write_text(json.dumps({
        "name": "Unseen",
        "mounts": {"std": os.path.relpath(stdlib, work)},
        "native-extensions": ["nat"],
    }))
    (work / "src").mkdir()
    source = work / "src/Lib.antt"
    cache = work / "cache"
    source.write_text(source_text)
    command("antt", "check", "-j", "1", source.parent, cache=cache)
    flags = [flag for claim in claims for flag in ("--show", claim)]
    audit = command("antt-core", "--kernel", "both", "--allow-native-ext", "nat",
                    "-j", "1", *flags, cache, cache=cache).stdout
    (OUT / "unseen-audit.txt").write_text(audit)
    lines = audit.splitlines()
    audited = [lines[i - 1].split('"')[1] for i, line in enumerate(lines)
               if line.startswith("-- it rests on ") and line.endswith("; axioms: none")]
    require(audit.rstrip().endswith("passed") and "kernel: new" in audit
            and "kernel: proved" in audit and sorted(audited) == sorted(claims),
            f"incomplete named kernel audit ({len(audited)} axiom-free entries)")
    print(f"PASS {len(claims)} equations with both AnTT kernels, no axioms")
    return source, cache


def main():
    terms = (OUT / "unseen-terms.antt").read_text()
    keys = [tuple(line.split("\t")) for line in
            (OUT / "unseen-keys.tsv").read_text().splitlines()]
    names = re.findall(r"^abbrev pub ([a-z0-9-]+) : ℕ → ℕ$", terms, re.M)
    inputs = ("0", "1", "2", "5", "13", "32", "64")
    require(len(names) == len(set(names)) == 16 and
            keys == [(name, n) for name in names for n in inputs],
            "incomplete sealed term or input set")

    answers = {}
    for line in (OUT / "unseen-answers.tsv").read_text().splitlines():
        match = re.fullmatch(r"([a-z0-9-]+)\t(0|[1-9][0-9]*)\t(0|[1-9][0-9]*)", line)
        require(match, f"invalid raw answer row {line!r}")
        name, n, value = match.groups()
        require((name, n) not in answers, f"duplicate raw answer for {name} at {n}")
        answers[name, n] = value
    require(answers.keys() == set(keys),
            f"raw answer keys differ: missing {sorted(set(keys) - answers.keys())}, "
            f"extra {sorted(answers.keys() - set(keys))}")

    prelude = (HERE / "Prelude.antt").read_text()
    list_ops = (HERE / "ListLaws.antt").read_text()
    base = ("from std.List use List, [], ◌∷◌\n" + prelude +
            "\n" + list_ops[list_ops.index("abbrev emptyL"):list_ops.index("-- The map")] +
            terms)
    combined = base + "".join(proof(name, n, answers[name, n]) for name, n in keys)
    (OUT / "unseen.antt").write_text(combined)
    claims = [f"Unseen.answer-{name}-{n}" for name, n in keys]
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        source, cache = replay(Path(directory), combined, claims)
        name, n = keys[0]
        wrong = int(answers[name, n]) + 1
        source.write_text(base + proof(name, n, str(wrong)))
        run = command("antt", "check", "--no-cache", source, cache=cache, failure=True)
        diagnostic = run.stderr + run.stdout
        require(f"BoundaryMismatch: in `answer-{name}-{n}`" in diagnostic
                and f"the two values are `{wrong}` (found) and `{answers[name, n]}` (required)"
                in diagnostic,
                diagnostic)
        print(f"PASS rejected wrong value for {name} at {n} with a path type mismatch")


if __name__ == "__main__":
    main()
