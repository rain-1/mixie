"""Build and independently audit five stock bootstrap proof projects."""
import argparse
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path[:0] = [str(BASE / "reuse"), str(HERE.parent / "joint")]
from definitions import MOUNTS, command, require
from joint import items
from prepare import objects, signatures
from store import audit, digest, key

ROOTS = ("abi", "certificate", "composition", "facts", "templatelaw5")
CLAIMS = {
    "abi": ["SolBootstrapABI.load-address", "SolBootstrapABI.borrowed-preserved"],
    "certificate": ["SolBootstrapCertificate.matching", "SolBootstrapCertificate.behavior"],
    "composition": ["SolBootstrapComposition.second-projection",
                    "SolBootstrapComposition.third-projection"],
    "facts": ["SolBootstrapFacts.merge-incoming", "SolBootstrapFacts.add-sound"],
    "templatelaw5": ["SolBootstrapTemplateLaw.request-agreement",
                     "SolBootstrapTemplateLaw.serialized-agreement"],
}


def prepare(directory: Path) -> dict[str, Path]:
    """Copy stock sources and mount settings into fresh independent projects."""
    projects = {}
    for name in ROOTS:
        original = BASE / name
        project = directory.resolve() / name
        shutil.copytree(original / "src", project / "src")
        config = json.loads((original / "antt-project.json").read_text())
        config["mounts"].update(MOUNTS)
        (project / "antt-project.json").write_text(json.dumps(config, indent=2) + "\n")
        projects[name] = project
    return projects


def check_identity(found, expected):
    require(found == expected, "stock root identity changed")


def run(directory):
    results = {}
    for name, project in prepare(directory).items():
        source = project / "src"
        cache = project / "cache"
        command("antt", "check", "-j", "1", source, cache=cache)
        before = objects(cache)
        log = project / "audit.log"
        audit(cache, CLAIMS[name], log)
        check_identity(objects(cache), before)
        results[name] = dict(
            sources={str(path.relative_to(source)): digest(path)
                     for path in sorted(source.rglob("*.antt"))},
            modules=len(before),
            items=items(log.read_text(), len(before)),
            objects=key(before),
            statements=key(signatures(log, CLAIMS[name])),
        )
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--record", action="store_true", help="print identities without comparing pins")
    args = parser.parse_args()
    results = run(args.work)
    if not args.record:
        check_identity(results, json.loads((HERE / "roots.json").read_text()))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
