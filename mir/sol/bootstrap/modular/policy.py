"""Eligibility for the frozen fresh-client AnTT experiment."""
from hashlib import sha256
import json
from pathlib import Path

from planner import choose

BOOTSTRAP = Path(__file__).resolve().parents[1]
RESULTS = BOOTSTRAP / "derive/results"
VARIANTS = {"new": ("Take", "Offsets"), "proved": ("Offsets",)}
LAWS = {
    "Take": ("batch-law", "region-law"),
    "Offsets": ("walk-law", "full-blocks-law"),
}
WIDTHS = {"Take": 8, "Offsets": 32}
PARENTS = {"Take": ("Bytes",), "Offsets": ("Bytes", "Checksum")}
GRAPH_PIN = "0602e4ad0617cf00e9ebfa14b79ec58990cb69919fec7612bb310a2ca84946ff"
CONTROL_PINS = {
    "sites.py": "48734c79f6cac7df805fbaf960e5ebabd3b281ccaa80dcfa0a84ac7c7f1fe1fe",
    "Controls.antt": "7077d4708438b45886052b3aa11f66892f81ff1107bfa2a4c6ed3fb6f4664d01",
}


def source_graph(table):
    """Snapshot the stock InstrTable module paths and bytes."""
    root = table / "src"
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in root.rglob("*.antt")}


def _digest(data):
    return sha256(data).hexdigest()


def _review():
    """Read the repository review record outside any caller-owned source store."""
    try:
        if any(_digest((BOOTSTRAP / "reuse" / name).read_bytes()) != pin
               for name, pin in CONTROL_PINS.items()):
            return {}
        # The archive records the generator hashes used for the historical run.
        # The live receipts are re-established by probes/review.py.
        return json.loads((BOOTSTRAP / "modular/probes/review.json").read_text())
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def select(kernel, *, experimental=False, graph=None, environment=None,
           sources=None, budget=5_000, effects=None):
    """Return the entire eligible variant set, or () for stock."""
    if experimental is not True or not isinstance(kernel, str) or kernel not in VARIANTS:
        return ()
    if (type(budget) is not int or budget < 0 or not isinstance(graph, dict)
            or not isinstance(sources, dict) or not isinstance(effects, dict)):
        return ()
    if any(not isinstance(path, str) or type(data) is not bytes
           for path, data in graph.items()):
        return ()
    graph_digests = {path: _digest(data) for path, data in graph.items()}
    encoded = json.dumps(graph_digests, sort_keys=True, separators=(",", ":")).encode()
    if _digest(encoded) != GRAPH_PIN:
        return ()

    wanted = VARIANTS[kernel]
    sizes = {}
    reviewed = _review()
    try:
        for name in wanted:
            receipt = reviewed[name]
            identity = receipt["identity"]
            source = sources.get(name)
            laws = LAWS[name]
            parents = {dep: graph_digests[f"{dep}.antt"] for dep in PARENTS[name]}
            if (effects.get(name) != "pure" or type(source) is not bytes
                    or environment is None or identity["env"] != environment
                    or identity["kind"] != name or identity["width"] != WIDTHS[name]
                    or identity["parents"] != parents
                    or receipt["source"] != _digest(source)
                    or receipt["claims"] != [f"InstrTable.Fast{name}.{law}" for law in laws]):
                return ()
            lines = source.splitlines()
            if any(not any(line.startswith(f"pub {law} : ".encode()) for line in lines)
                   for law in laws):
                return ()
            sizes[name] = len(source)
    except (KeyError, TypeError):
        return ()
    return wanted if tuple(choose(sizes, budget)) == wanted else ()


def check_selected(selection, verify):
    """Run the caller's verifier once, including for the stock selection."""
    if verify(selection) is not True:
        raise ValueError("AnTT verification failed")
