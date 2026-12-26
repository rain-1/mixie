"""Link reviewed call sites in scratch copies. Never modify production proof files."""
import json
import shutil
import sys
from definitions import BASE, TABLE, MOUNTS, require
from sites import edit
sys.path.insert(0, str(BASE / "theorem8"))
import replay as theorem

# Every replacement binds only a width or the writer's continuation. Explicit
# entries make the footprint and the fallback on a new consumer reviewable.
SITES = {
    "Wire": [
        ("andthen (le 4)", "andthen readFour"),
        ("andthen (le 8)", "andthen readEight"),
        ("andthen byte", "andthen readOne"),
        ("to-le 4 (length body) ++ body", "pushFour (length body) body"),
        ("to-le 8 v", "putEight v"),
    ],
    "Unit": [
        ("andthen (le 4)", "andthen readFour"),
        ("andthen (le 8)", "andthen readEight"),
        ("le 4 0 depth", "readFour 0 depth"),
        ("to-le 8 x.id ++ to-compact (length x.name) ++ x.name ++ to-le 4 (length packed) ++ packed",
         "pushEight x.id (to-compact (length x.name) ++ x.name ++ pushFour (length packed) packed)"),
        ("to-le 8 (length versions) ++ versions ++ seal (to-le 4 u.depth)\n"
         "        ++ seal (functions ++ declarations ++ to-compact 0)",
         "pushEight (length versions) (versions ++ seal (putFour u.depth)\n"
         "        ++ seal (functions ++ declarations ++ to-compact 0))"),
    ],
    "Checksum": [
        ("to-le 8 (finish", "putEight (finish"),
    ],
    "Image": [
        ("to-le 8 w ++ words-bytes ws", "pushEight w (words-bytes ws)"),
    ],
}


def link(name, text):
    imports = []
    for old, new in SITES[name]:
        require(old in text, f"missing {name} site {old}")
        text = text.replace(old, new)
    for size in ("One", "Four", "Eight"):
        variants = [op + size for op in ("put", "push", "read") if op + size in text]
        if variants:
            imports.append(f"from InstrTable.Fast{size} use " + ", ".join(variants))
    return "\n".join(imports) + "\n" + text


def library(root, artifacts=None, *, fixed=False):
    shutil.copytree(TABLE / "src", root / "src")
    project = json.loads((TABLE / "antt-project.json").read_text())
    project["mounts"] = MOUNTS
    (root / "antt-project.json").write_text(json.dumps(project))
    if artifacts and fixed:
        for module in SITES:
            path = root / "src" / f"{module}.antt"
            path.write_text(link(module, path.read_text()))
    if artifacts:
        lib = root / "src/Lib.antt"
        kinds = [p.stem[4:] for p in sorted(artifacts.glob("Fast*.antt"))]
        if not fixed:
            for name in ("Wire", "Unit", "Image", "Checksum"):
                path = root / f"src/{name}.antt"
                path.write_text(edit(name, path.read_text(), kinds))
        for path in sorted(artifacts.glob("Fast*.antt")):
            shutil.copyfile(path, root / "src" / path.name)
            lib.write_text(lib.read_text() + f"\npub mod {path.stem}\n")
    return root


def linked(root, table, *, changed=False):
    root.mkdir()
    d = BASE / "theorem8"
    words = theorem.linked_graph()
    if changed:
        words[0] ^= 1
    src = (d / "Linked.antt").read_text()
    imports, body = src.split("\n\n", 1)
    parts = theorem.definitions() + [(BASE / "producer7/Simulation.antt").read_text(),
             theorem.graph_module(words), (d / "Interface.antt").read_text(),
             (d / "Audit.antt").read_text(), body]
    source, _, _ = theorem.setup(root, parts)
    config = root / "antt-project.json"
    project = json.loads(config.read_text())
    project["mounts"]["InstrTable"] = str(table.resolve())
    config.write_text(json.dumps(project))
    source.write_text(theorem.IMPORTS + imports + "\n" + source.read_text())
    return root
