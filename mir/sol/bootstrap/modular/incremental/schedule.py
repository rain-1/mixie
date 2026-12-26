"""Plan scale workload root checks from validated object-cache hits."""
import json
import re
from pathlib import Path

OWNERS = {
    "SolBootstrapABI": "abi",
    "SolBootstrapCertificate": "certificate",
    "SolBootstrapComposition": "composition",
    "SolBootstrapFacts": "facts",
    "SolBootstrapTemplateLaw": "templatelaw5",
    "InstrTable": "instrtable",
    "MirSem": "mirsem",
    "Heap": "heap",
    "CoreCalls": "corecalls",
    "SegCert": "segcert",
}
PROJECTS = tuple(OWNERS.values())  # scale/workload.py order
PINS = Path(__file__).resolve().parents[1] / "scale" / "pins.json"
OBJECT = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*\.oantt")
DIGEST = re.compile(r"[0-9a-f]{64}")


def plan(expected: dict[str, str], hits: list[str]) -> list[str]:
    """Return covering project keys in workload order."""
    if not isinstance(expected, dict) or not isinstance(hits, list):
        raise ValueError("expected an object digest map and a hit list")
    graphs = json.loads(PINS.read_text())["graphs"]
    separate = graphs["separate"]["files"]
    known = set().union(*(graph["files"]["joint"]
                          for name, graph in graphs.items() if name != "separate"))
    for name, digest in expected.items():
        if (not isinstance(name, str) or not OBJECT.fullmatch(name) or name not in known
                or not isinstance(digest, str) or not DIGEST.fullmatch(digest)):
            raise ValueError(f"invalid expected object: {name!r}")
    if any(not isinstance(hit, str) or hit not in expected for hit in hits):
        raise ValueError("cache hits must name expected objects")

    roots = set()
    shared = []
    for name in sorted(expected.keys() - set(hits)):
        prefix = name.split(".", 1)[0]
        if prefix in OWNERS:
            roots.add(OWNERS[prefix])
        else:
            candidates = [root for root in PROJECTS if name in separate[root]]
            if not candidates:
                raise ValueError(f"no pinned producer for {name}")
            shared.append(candidates)

    for candidates in shared:
        if roots.isdisjoint(candidates):
            roots.add(candidates[0])
    return [root for root in PROJECTS if root in roots]
