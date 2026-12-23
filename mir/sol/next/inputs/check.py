#!/usr/bin/env python3
"""Replay admitted client MIR through the existing native shared libraries."""
import argparse
import ctypes
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "mir/mvp"))

import abstract as ai
import backend
import bootstrap
import mir_front as front
import reflect
import stack
from frontend import need
from stage import reject


def native_entry(path):
    entry = ctypes.CDLL(str(path)).compiled
    entry.argtypes = [ctypes.POINTER(bootstrap.Word), bootstrap.Word, bootstrap.Word]
    entry.restype = bootstrap.Word
    return entry


def proposal(expression):
    return stack.PRE + "abbrev raw : List Function\nraw = " + expression + "\n" + stack.WIRE


def replay(work, source, importer, analyzer, env, budget, expected):
    text = proposal(source.read_text())
    lib = reflect.prepare(work / "wire", text, env)
    wire = list(map(int, backend.decode(reflect.normal(lib, "wire", env))))
    image = stack.invoke(importer, wire)
    text += reflect.returned(wire).replace("returned", "events")
    text += "pub sent : events ≡ wire\nsent = refl\n"
    text += reflect.returned(image).replace("returned", "supplied")
    text += "pub fed : supplied ≡ image\nfed = refl\n" + front.ADMIT
    lib.write_text(text)
    reflect.check(lib, env)

    result, trials, fallbacks = ai.optimize(analyzer, image, budget)
    candidate = work / "residual"
    text += f"abbrev budget : ℕ\nbudget = {budget}\n" + reflect.returned(result)
    entry = ai.build(candidate, text, env, mir=True)
    lib = candidate / "src/Lib.antt"
    lib.write_text(lib.read_text() + stack.FINAL)
    reflect.check(lib, env)
    output = stack.export(lib, env)
    with lib.open("a") as generated:
        generated.write("\npub exported : installed ≡ " + output + "\nexported = refl\n")
    reflect.check(lib, env)

    smoke = ""
    if expected is not None:
        memory = (bootstrap.Word * 65536)()
        value = entry(memory, 11, 6)
        need(value == expected, f"{source.name}: expected {expected}, got {value}")
        need("cond " not in output, f"{source.name}: known branch was not eliminated")
        smoke = f", residual(11, 6) = {value}"
    print(f"{source.name}: {len(wire)} events, {len(image)} → {len(result)} image words, "
          f"{trials} trials, {fallbacks} fallbacks{smoke}", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clients", metavar="MIR", type=Path, nargs="*")
    parser.add_argument("--budget", type=int, default=3, choices=range(17))
    args = parser.parse_args()
    defaults = [(HERE / "add.mir", 17), (HERE / "select.mir", 13)]
    clients = [(source, None) for source in args.clients] or defaults
    artifacts = ROOT / "out/stack"
    with tempfile.TemporaryDirectory(prefix="mixie-inputs-") as directory:
        work = Path(directory)
        env = dict(os.environ)
        env.setdefault("ANTT_CACHE_DIR", str(work / "cache"))
        # Check a syntactically valid table with an unsupported entry ABI
        # before loading or calling either native producer.
        known = (ROOT / "mir/mvp/abstract/relocated.mir").read_text()
        reject(proposal(known), "result = int u64", "result = Ty.bool", "reconstructed", env)

        importer = native_entry(artifacts / "importer/mixie.so")
        analyzer = native_entry(artifacts / "analyzer/mixie.so")
        results = []
        for i, (source, expected) in enumerate(clients):
            results.append(replay(work / str(i), source, importer, analyzer, env, args.budget, expected))
        if not args.clients:
            need(results[0] != results[1], "the two clients produced identical residual streams")


if __name__ == "__main__":
    main()
