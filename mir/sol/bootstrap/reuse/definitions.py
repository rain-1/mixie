"""Specialize the actual imported AnTT definitions by normalizing open terms."""

import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
TABLE = BASE / "instrtable"
LIB = HERE.parents[4] / "rattle/antt/lib"
NAMES = {1: "One", 4: "Four", 8: "Eight"}
IMPORTS = """from Prim.Native.Nat use ℕ, ◌+◌, ◌*◌, ◌/◌, ◌%◌
from std.List use List, [], ◌∷◌, ◌++◌
from InstrTable.Bytes use le, to-le, Parser, Parsed, Result, ok, error, truncated
"""
MOUNTS = {"native": str(LIB / "native"), "std": str(LIB)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def command(*args, cache=None, status=0):
    env = dict(os.environ)
    if cache:
        env["ANTT_CACHE_DIR"] = str(cache.resolve())
    r = subprocess.run(args, text=True, capture_output=True, env=env)
    if r.returncode != status:
        raise RuntimeError(f"{args} returned {r.returncode}\n{(r.stdout + r.stderr)[:2000]}")
    return r


def project(root, name, table=None):
    (root / "src").mkdir(parents=True)
    mounts = dict(MOUNTS)
    if table:
        mounts["InstrTable"] = str(table.resolve())
    config = {"name": name, "native-extensions": ["nat"], "mounts": mounts}
    (root / "antt-project.json").write_text(json.dumps(config))


def prefix(k, full):
    names = [f"b{i}" for i in range(k)]
    tail = "rest" if full else "[]"
    pattern = " ∷ ".join([*names, tail])
    return names + (["rest"] if full else []), f"({pattern})" if k else tail


def generate(root, width):
    """Split only on the list spine. Bytes, position and tail remain variables."""
    name = NAMES[width]
    project(root, "Probe", TABLE)
    probe = root / "src/Lib.antt"
    queries = {}
    if width > 1:
        queries["put"] = ("ℕ → List ℕ", "v", f"to-le {width} v")
        queries["push"] = ("ℕ → List ℕ → List ℕ", "v rest", f"to-le {width} v ++ rest")
    for k in range(width + 1):
        params, pattern = prefix(k, k == width)
        sig = "ℕ → " * (1+k) + ("List ℕ → " if k == width else "") + "Result (Parsed ℕ)"
        queries[f"case-{k}"] = (sig, " ".join(["p", *params]), f"le {width} p {pattern}")
    probe.write_text(IMPORTS + "".join(f"\nabbrev pub probe-{key} : {ty}\nprobe-{key} {args} = {body}\n"
                                      for key, (ty, args, body) in queries.items()))
    cache = root / "cache"
    command("antt", "check", probe.parent, cache=cache)
    bodies = {}
    for key, (_, args, _) in queries.items():
        term = command("antt", "nf", probe, "probe-" + key, cache=cache).stdout.strip()
        header = "λ " + args + ". "
        require(term.startswith(header) and "elim " not in term, f"unexpected normal form: {term}")
        bodies[key] = term.removeprefix(header).replace("ok record {", "ok (record {")
        if "ok (record {" in bodies[key]:
            bodies[key] += ")"
    source = IMPORTS
    proofs = ""
    if width > 1:
        for key in ("put", "push"):
            ty, args, expr = queries[key]
            binders = "(v : ℕ)" + (" (rest : List ℕ)" if key == "push" else "")
            source += f"\nabbrev pub {key}{name} : {ty}\n{key}{name} {args} = {bodies[key]}\n"
            proofs += (f"\npub {key}{name}-law : {binders} → {key}{name} {args} ≡ {expr}\n"
                       f"{key}{name}-law {args} = refl\n")
    source += f"\nabbrev pub read{name} : Parser ℕ\n"
    proofs += f"\npub read{name}-law : (p : ℕ) (xs : List ℕ) → read{name} p xs ≡ le {width} p xs\n"
    for k in range(width + 1):
        _, pattern = prefix(k, k == width)
        source += f"read{name} p {pattern} = {bodies[f'case-{k}']}\n"
        proofs += f"read{name}-law p {pattern} = refl\n"
    return source, proofs
