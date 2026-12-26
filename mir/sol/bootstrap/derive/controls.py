"""Audit generated modules under a typed consumer and reject damaged candidates."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from prepare_clients import REUSE, environment, store
from definitions import TABLE, command, project, require
from trials import validate
from prepare import signatures


def controls(root):
    manifest = json.loads((root / "manifest.json").read_text())
    validate(root, manifest)
    table = root / "table-generated"
    env = environment()
    entries = []
    for data in manifest["receipts"]["generated"].values():
        spec = data["identity"]
        entries.append((root / "generated" / store.key(spec), spec))
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        consumer = folder / "reader"
        project(consumer, "Reader", table)
        shutil.copyfile(REUSE / "Controls.antt", consumer / "src/Lib.antt")
        store.install(entries, consumer, env)
        command("antt", "check", "-j", "1", consumer / "src", cache=consumer / "cache")
        names = ("client-law", "empty", "two-blocks", "rest", "short", "bad-region",
                 "short-region", "exact-region", "large-cursor", "no-blocks", "partial-block",
                 "one-block", "plus-one", "next-block")
        store.audit(consumer / "cache", ["Reader."+n for n in names], consumer / "audit.log")
        print("PASS typed substitution and 13 boundary equations")
        for entry, spec in entries:
            kind = spec["kind"]
            stem = "Fast" + kind
            copy = folder / entry.name
            shutil.copytree(entry, copy)
            obj = copy / f"cache/InstrTable.{stem}.oantt"
            obj.write_bytes(obj.read_bytes()[:-1])
            try:
                store.verify(copy, spec)
            except ValueError as exc:
                require("object mismatch" in str(exc), "unexpected receipt error")
            else:
                raise ValueError("truncated object accepted")
            bad = folder / stem
            project(bad, "InstrTable")
            for dep in spec["parents"]:
                shutil.copyfile(TABLE / f"src/{dep}.antt", bad / f"src/{dep}.antt")
            (bad / "src/Lib.antt").write_text("".join(
                f"pub mod {name}\n" for name in [*spec["parents"], stem]))
            original = (entry / f"src/{stem}.antt").read_text()
            if kind == "Take":
                changed = original.replace("batch n (p + 1", "batch n (p + 0", 1)
                law = "batch-law"
            else:
                changed = original.replace("mix l.a ", "mix l.b ", 1)
                law = "walk-law"
            require(changed != original, "mutation missed")
            (bad / f"src/{stem}.antt").write_text(changed)
            rejected = command("antt", "check", "-j", "1", bad / "src", cache=bad / "cache", status=1)
            diagnostics = rejected.stderr + rejected.stdout
            require(law in diagnostics and "TypeMismatch" in diagnostics,
                    f"wrong rejection for {stem}: {diagnostics[:500]}")
            print(f"PASS {stem} truncated object rejected and mutation failed at {law}")

    for group in ("table", "theorem", "codec"):
        names = ["Codec.decode-law", "Codec.encode-law"] if group == "codec" else [
            claim for data in manifest["receipts"]["generated"].values() for claim in data["claims"]]
        expected = signatures(root / (group+"-hand") / "audit.log", names)
        actual = signatures(root / (group+"-generated") / "audit.log", names)
        require(expected == actual, "different law signatures")
    print("PASS hand-directed and generated law statements agree")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    controls(cli.parse_args().work.resolve())
