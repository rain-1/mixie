"""Measure reference frontend admission and Words recovery on the slice sources."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

CHALLENGES = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CHALLENGES.parent / "frontend"))
from export import HERE, PIN, RATTLE, REFERENCE, ROOT, normal_form, require, words_results

CASES = ("spaced", "frog")


def main():
    revision = subprocess.check_output(
        ["git", "-C", RATTLE, "rev-parse", "HEAD"], text=True
    ).strip()
    require(revision == PIN, f"Rattle must be at {PIN}, found {revision}")
    out = ROOT / "out/sol/slices"
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="reference-", dir=out))
    config = json.loads((REFERENCE / "antt-project.json").read_text(encoding="utf-8"))
    config["name"] = "SolSliceAdmission"
    config["mounts"] = {key: str((REFERENCE / path).resolve())
                        for key, path in config["mounts"].items()}
    config["mounts"].update(Mixer=str(ROOT / "mir"), RattleReference=str(REFERENCE.resolve()))
    (work / "antt-project.json").write_text(json.dumps(config), encoding="utf-8")
    src = work / "src"
    src.mkdir()
    (src / "Lib.antt").write_text(
        "".join(f"mod {case.capitalize()}\n" for case in CASES), encoding="utf-8"
    )
    template = (HERE / "Probe.antt.in").read_text(encoding="utf-8")
    env = dict(os.environ)
    env.setdefault("ANTT_CACHE_DIR", str(out / "cache"))
    env.setdefault("TMPDIR", str(work))
    print(work.relative_to(ROOT), flush=True)
    rows = {}
    for case in CASES:
        source = (CHALLENGES / case / f"{case}.rt").read_bytes()
        literal = json.dumps(source.decode("utf-8"), ensure_ascii=False)
        (src / f"{case.capitalize()}.antt").write_text(
            template.replace("@SOURCE@", literal), encoding="utf-8"
        )
        raw = normal_form(src, case, "words", env)
        (work / f"{case}.words.txt").write_text(raw, encoding="utf-8")
        row = {"source_sha256": sha256(source).hexdigest()}
        if raw.strip().startswith("refused ("):
            row.update(frontend=raw.strip(), words="not reached")
        else:
            functions = words_results(raw)
            row.update(frontend="accepted", words=[
                {"id": ident, "name": name, "recovered": recovered}
                for ident, (name, recovered) in functions.items()
            ])
        rows[case] = row
        print(f"{case}: {row['frontend']}; Words: {row['words']}", flush=True)
    report = {"rattle_revision": revision, "cases": rows}
    (work / "admission.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Slice admission probe failed: {error}")
