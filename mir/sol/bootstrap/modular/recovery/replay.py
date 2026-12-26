import argparse
from hashlib import sha256
import os
from pathlib import Path
import shutil
import sys
import tempfile
import subprocess

MODULAR = Path(__file__).resolve().parents[1]
REUSE = MODULAR.parent / "reuse"
sys.path[:0] = [str(MODULAR), str(REUSE)]

import artifacts
import definitions
from definitions import TABLE, command, project, require
from store import audit, fingerprint

MODULES = {"FastTake": ("Bytes",), "FastOffsets": ("Bytes", "Checksum")}
CLAIMS = ("client-law", "empty", "two-blocks", "rest", "short", "bad-region",
          "short-region", "exact-region", "large-cursor", "no-blocks", "partial-block",
          "one-block", "plus-one", "next-block")
STOCK = {
    "FastTake": """from InstrTable.Bytes use Parser, take, region
from Prim.Native.Nat use ℕ
from std.List use List
from std.Path use ◌≡◌, refl

abbrev pub batch : ℕ → Parser (List ℕ)
batch n p xs = take n p xs

abbrev pub packed-region : {A : Type 0} → ℕ → Parser A → Parser A
packed-region n m p xs = region n m p xs

pub batch-law : (n p : ℕ) (xs : List ℕ) → batch n p xs ≡ take n p xs
batch-law n p xs = refl

pub region-law : {A : Type 0} (n : ℕ) (m : Parser A) (p : ℕ) (xs : List ℕ) →
    packed-region n m p xs ≡ region n m p xs
region-law n m p xs = refl
""",
    "FastOffsets": """from InstrTable.Checksum use checksum
from Prim.Native.Nat use ℕ
from std.List use List
from std.Path use ◌≡◌, refl

abbrev pub full-blocks : List ℕ → List ℕ
full-blocks xs = checksum xs

pub full-blocks-law : (xs : List ℕ) → full-blocks xs ≡ checksum xs
full-blocks-law xs = refl
""",
}


def digest(data):
    return sha256(data).hexdigest()


def identities(parents, reviewed, env):
    graph = {name: {"interface": name, "body": digest(data), "deps": {}}
             for name, data in parents.items()}
    graph["Checksum"]["deps"]["Bytes"] = True
    for name, deps in MODULES.items():
        graph[name] = {"interface": name, "body": digest(reviewed[name]),
                       "deps": dict.fromkeys(deps, True)}
    return {name: artifacts.key(name, graph, {"probe": 1}, env) for name in MODULES}


def interrupted_publish(store, key, expected, source):
    pid = os.fork()
    if pid == 0:
        # Exit after the complete temporary source is synced, before its rename.
        def interrupt(_temporary, _target):
            os._exit(73)

        artifacts.os.replace = interrupt
        try:
            artifacts.publish(store, key, expected, source)
        finally:
            os._exit(74)
    _, status = os.waitpid(pid, 0)
    require(os.waitstatus_to_exitcode(status) == 73, "interruption missed rename")
    require(any(store.glob(".source-*")), "interruption left no temporary source")


def select(store, keys, expected):
    sources = {}
    hits = []
    for name in MODULES:
        source = artifacts.load(store, keys[name], expected[name])
        if source is None:
            sources[name] = STOCK[name].encode()
        else:
            sources[name] = source
            hits.append(name)
    return sources, hits


def check(root, parents, sources):
    table = root / "table"
    project(table, "InstrTable")
    for name, content in {**parents, **sources}.items():
        (table / "src" / f"{name}.antt").write_bytes(content)
    (table / "src/Lib.antt").write_text(
        "".join(f"pub mod {name}\n" for name in [*parents, *sources]))
    reader = root / "reader"
    project(reader, "Reader", table)
    client = reader / "src/Lib.antt"
    shutil.copyfile(REUSE / "Controls.antt", client)
    cache = reader / "cache"
    command("antt", "check", "-j", "1", reader / "src", cache=cache)
    audit(cache, [f"Reader.{name}" for name in CLAIMS], root / "audit.log")
    print(f"PASS {root.name}: fourteen public claims checked by both stock kernels", flush=True)
    return cache


def reject_changed_proof(work, cache):
    proof = work / "Proof.core.antt"
    signature = r'''"Recovery.empty" : Path "Prim.Native.Nat.ℕ" (\nat 0) (\nat 0)'''
    valid = r'''"Recovery.empty" = ⟨_⟩ (\nat 0)'''
    changed = valid.replace("nat 0", "nat 1")
    for kernel in ("new", "proved"):
        args = ("antt-core", "--kernel", kernel, "--allow-native-ext", "nat",
                "-j", "1", cache, proof)
        proof.write_text(f"{signature}\n{valid}\n")
        command(*args)
        proof.write_text(f"{signature}\n{changed}\n")
        verdict = subprocess.run(args, text=True, capture_output=True)
        output = verdict.stdout + verdict.stderr
        (work / f"changed-{kernel}.log").write_text(output)
        require(verdict.returncode == 1 and "Recovery.empty" in output
                and "BoundaryMismatch" in output, f"{kernel} did not reject changed proof: {output}")
        print(f"PASS {kernel}: changed proof rejected without stock fallback", flush=True)


def run(work):
    store = work / "store"
    parents = {name: (TABLE / f"src/{name}.antt").read_bytes()
               for name in ("Bytes", "Checksum")}
    reviewed = {name: (MODULAR.parent / f"derive/results/{name}.antt").read_bytes() for name in MODULES}
    expected = {name: digest(source) for name, source in reviewed.items()}
    env = fingerprint()
    keys = identities(parents, reviewed, env)
    check(work / "original", parents, reviewed)

    interrupted_publish(store, keys["FastTake"], expected["FastTake"], reviewed["FastTake"])
    sources, hits = select(store, keys, expected)
    require(hits == [], "temporary source visible after restart")
    check(work / "interrupted-stock", parents, sources)
    for name, source in reviewed.items():
        artifacts.publish(store, keys[name], expected[name], source)
    sources, hits = select(store, keys, expected)
    require(hits == list(MODULES) and sources == reviewed, "restart did not recover exact sources")
    cache = check(work / "recovered", parents, sources)
    reject_changed_proof(work, cache)

    (store / keys["FastTake"]).write_bytes(reviewed["FastTake"][:-1])
    sources, hits = select(store, keys, expected)
    require(hits == ["FastOffsets"], "corruption did not fall back independently")
    check(work / "corrupt-stock", parents, sources)
    artifacts.publish(store, keys["FastTake"], expected["FastTake"], reviewed["FastTake"])

    drift = dict(parents, Checksum=parents["Checksum"] + b"\n-- changed dependency source\n")
    drift_keys = identities(drift, reviewed, env)
    sources, hits = select(store, drift_keys, expected)
    require(hits == ["FastTake"], "dependency drift did not fall back independently")
    check(work / "drift-stock", drift, sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Exercise the private generated source store")
    parser.add_argument("--lib", type=Path, default=definitions.LIB)
    parser.add_argument("--work", type=Path)
    args = parser.parse_args()
    definitions.LIB = args.lib.resolve()
    definitions.MOUNTS = {"native": str(definitions.LIB / "native"), "std": str(definitions.LIB)}
    import store
    store.LIB = definitions.LIB
    if args.work:
        work = args.work.resolve()
        work.mkdir()
        run(work)
    else:
        with tempfile.TemporaryDirectory() as work:
            run(Path(work))
