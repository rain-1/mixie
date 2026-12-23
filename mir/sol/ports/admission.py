"""Record empty-core reference frontend refusals separately from Words recovery."""
import json
import os
from pathlib import Path
import sys
import tempfile

from check import ROOT, SOURCES, digest

sys.path.insert(0, str(ROOT / "mir/sol/frontend"))
from export import HERE, REFERENCE, normal_form, words_results


def main():
    out = ROOT / "out/sol/ports"
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="reference-", dir=out))
    print(work, flush=True)
    config = json.loads((REFERENCE / "antt-project.json").read_text())
    config["name"] = "SourcePorts"
    config["mounts"] = {key: str((REFERENCE / path).resolve())
                        for key, path in config["mounts"].items()}
    config["mounts"].update(Mixer=str(ROOT / "mir"), RattleReference=str(REFERENCE.resolve()))
    (work / "antt-project.json").write_text(json.dumps(config))
    src = work / "src"
    src.mkdir()
    template = (HERE / "Probe.antt.in").read_text()
    modules = {name: f"Example{n}" for n, name in enumerate(SOURCES)}
    (src / "Lib.antt").write_text("".join(f"mod {mod}\n" for mod in modules.values()))
    for name, mod in modules.items():
        literal = json.dumps(SOURCES[name].read_text(), ensure_ascii=False)
        (src / f"{mod}.antt").write_text(template.replace("@SOURCE@", literal))
    env = dict(os.environ, ANTT_CACHE_DIR=str(work / "cache"))
    rows = {}
    for name, mod in modules.items():
        raw = normal_form(src, mod, "words", env).strip()
        (work / f"{name}.txt").write_text(raw + "\n")
        row = {"source_sha256": digest(SOURCES[name])}
        if raw.startswith("refused ("):
            row.update(frontend=raw, words="not reached")
        else:
            functions = {fn: ok for fn, ok in words_results(raw).values()}
            recovered = functions[name.replace("-", "_")]
            row.update(frontend="accepted", words="recovered" if recovered else "declined")
        print(name, row["frontend"], row["words"], flush=True)
        rows[name] = row
    (work / "admission.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
