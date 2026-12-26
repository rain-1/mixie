"""Build the same checked clients with stock, hand-directed and derived definitions."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
REUSE = HERE.parent / "reuse"
sys.path.insert(0, str(REUSE))
from clients import library, linked
import codec
from definitions import TABLE, command, project, require
from prepare import BIND, LINKED, build, reviewed
import store

from parser_batch import generate as parser
from offsets import generate as offsets


def environment():
    env = store.fingerprint()
    env["derive"] = {name: store.digest(HERE / name) for name in
                     ("offsets.py", "parser_batch.py", "prepare_clients.py")}
    return env


def derive(root, kind, width, env):
    """Cold generation only. Receipts bind each independently checked object to its source."""
    start, cpu = time.monotonic_ns(), store.cpu_ns()
    spec = store.identity(kind, width, env)
    entry = root / store.key(spec)
    project(entry, "InstrTable")
    imports = list(spec["parents"])
    for dep in imports:
        shutil.copyfile(TABLE / f"src/{dep}.antt", entry / f"src/{dep}.antt")
    probe = entry / "probe"
    if kind == "Take":
        text = parser(probe, TABLE, width)
    else:
        require(kind == "Offsets" and width == 32, "unknown request")
        text = offsets(probe, TABLE)
    stem = "Fast" + kind
    module = entry / f"src/{stem}.antt"
    module.write_text(text)
    (entry / "src/Lib.antt").write_text("".join(f"pub mod {n}\n" for n in [*imports, stem]))
    command("antt", "check", "-j", "1", entry / "src", cache=entry / "cache")
    claims = [f"InstrTable.{stem}.{law}" for law in store.CLAIMS[kind]]
    store.audit(entry / "cache", claims, entry / "laws.log")
    data = dict(identity=spec, source=store.digest(module), claims=claims,
                object=store.digest(entry / f"cache/InstrTable.{stem}.oantt"),
                build_ns=time.monotonic_ns()-start, cpu_ns=store.cpu_ns()-cpu)
    (entry / "receipt.json").write_text(json.dumps(data, indent=2)+"\n")
    return entry, store.verify(entry, spec)


def setup(root):
    require(reviewed(TABLE), "changed source, retain ordinary definitions")
    root.mkdir(parents=True)
    manifest = dict(clients={}, receipts={}, preparation={})
    for mode in ("stock", "hand", "generated"):
        entries = []
        receipts = {}
        folder = None
        cpu = store.cpu_ns()
        env = environment() if mode == "generated" else store.fingerprint()
        if mode != "stock":
            make = derive if mode == "generated" else store.prepare
            for kind, size in (("Take", 8), ("Offsets", 32)):
                entry, receipt = make(root / mode, kind, size, env)
                entries.append((entry, receipt["identity"]))
                receipts[kind] = receipt
            folder = root / f"export-{mode}"
            store.export(entries, folder, env)
        manifest["receipts"][mode] = receipts
        manifest["preparation"][mode] = store.cpu_ns() - cpu
        for group, claims in (("table", BIND), ("theorem", BIND + LINKED)):
            cpu = store.cpu_ns()
            path = root / f"{group}-{mode}"
            if group == "table":
                table = library(path, folder)
            else:
                linked(path, table)
            data = build(path, claims, entries, env)
            data["client_cpu_ns"] = store.cpu_ns() - cpu
            manifest["clients"][path.name] = data
            stock = manifest["clients"][group + "-stock"]
            require(data["statements"] == stock["statements"], "changed public obligations")
            require(data["modules"] == stock["modules"] + len(entries), "changed client graph")
        if entries:
            cpu = store.cpu_ns()
            codec.check(root / f"codec-{mode}", table, entries, env)
            manifest["preparation"][mode] += store.cpu_ns() - cpu
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    setup(cli.parse_args().work.resolve())
