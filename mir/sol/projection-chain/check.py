"""Generate and check the expanded packed projection executions."""
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "mvp"))

import bootstrap
import correspondence
import projections
from compile import MIR, certificate, project, recheck, run
from frontend import encode, need

IMPORTS = """pub mod Threshold
use Mixer.StageRun as Run
use Mixer.StageReplay as Replay
use Mixer.StageRep as Rep
from Mixer.Words use Code, move, math, modulo, fetch, write, invoke, finish, test
from Prim.Native.Nat use zero, suc
from native.List use get_elem?
from std.Option use Option
"""

LEAVES = ("arg", "here", "walkL", "walkR", "loopL", "loopR")
SLOTS = ("x", "s", "l", "r", "u", "v")


def arena_for(trees):
    machine = bootstrap.Machine(None)
    p, i, a = map(machine.pack, trees)
    machine.mem[1] = p
    words = ", ".join(map(str, machine.mem[:machine.mem[0]]))
    fields = ",\n    ".join("S.fields " + " ".join(map(bootstrap.backend.term, row))
                           for row in machine.fields)
    text = f"""
abbrev start : B.Mem
start = record {{ ram = λ n. B.wide (elim (get_elem? [ {words} ] n) [
    some a ↦ a | none ↦ 0 ]); pool = [ {fields} ] }}

abbrev arena : Run.Arena
arena = Run.initial start (λ n _. omega) omega

abbrev mixie-root : ℕ
mixie-root = {p}

abbrev words-root : ℕ
words-root = {i}

abbrev client-root : ℕ
client-root = {a}
"""
    for tree, h in sorted(machine.cache.items(), key=lambda entry: entry[1]):
        word = machine.mem[h]
        desc, left, right = word & 0xFFFFFFFF, (word >> 32) & 65535, word >> 48
        kind, payload = desc % 256, desc // 256
        row = (f"row{h} : Rep.Row start {h} {desc} {left} {right}\n"
               f"row{h} = record {{ live = (omega, (omega, omega)); size = omega;"
               " lo = omega; hi = omega; word = refl }\n")
        match tree:
            case str():
                ty, proof = f"S.{LEAVES[desc]}", f"Rep.slot row{h} Rep.{SLOTS[desc]}"
            case ("atom", fields):
                args = " ".join(map(bootstrap.backend.term, fields[1:]))
                ty, proof = f"S.atom (S.fields {args})", f"Rep.atom {{i = {payload}}} row{h} refl"
            case ("quote", _):
                ty, proof = f"S.quote tree{left}", f"Rep.quote row{h} rep{left}"
            case ("branch", (key, _), _, _):
                test = f"{key} {payload}"
                ty = f"S.branch (S.{test}) tree{left} tree{right}"
                proof = f"Rep.branch row{h} (Rep.{test}) rep{left} rep{right}"
            case ("later", op, _, _):
                match op:
                    case ("label", _):
                        operator = f"S.label {payload}"
                        witness = f"Rep.label {payload}"
                    case ("build", maker):
                        if isinstance(maker, tuple):
                            operator = f"S.build (S.action {bootstrap.backend.term(maker[1])})"
                        else:
                            operator = f"S.build S.{maker}"
                        witness = f"Rep.build {payload} ({operator.removeprefix('S.build ')}) refl"
                    case str():
                        operator = f"S.{op}"
                        witness = f"Rep.{op}"
                    case _:
                        raise ValueError(f"Unknown operator {op!r}")
                ty = f"S.later ({operator}) tree{left} tree{right}"
                proof = f"Rep.later row{h} ({witness}) rep{left} rep{right}"
            case _:
                raise ValueError(f"Unknown tree node {tree!r}")
        text += (f"\nabbrev tree{h} : S.Tree\ntree{h} = {ty}\n"
                 f"{row}rep{h} : Rep.Rep start {h} tree{h}\nrep{h} = {proof}\n")
    for name, handle, tree in (("arg", 8, "S.arg"), ("mixie", p, "S.M"),
                               ("words", i, "W.interpreter"),
                               ("client", a, "W.encode client-code")):
        text += (f"\ninitial-{name} : Rep.Rep start {handle} ({tree})\n"
                 f"initial-{name} = rep{handle}\n")
    return text


CLAIMS = ("checked-bootstrap", "checked-mode", "checked-generator", "checked-compiler",
          "checked-residual", "meaning", "decoded-builder", "safe-client", "dynamic-exact", "dynamic")


def finish(root, source, entries, trees, env):
    need(len(entries) == 1, "expected one client entry point")
    entry, body = entries[0]
    source += f"""

abbrev client-id : ℕ
client-id = {entry}

abbrev client-code : Code
client-code = {encode(body)}
"""
    # The only host-packed values are the initial input trees.
    source += arena_for(trees)
    source += (HERE / "Replay.antt.in").read_text()
    examples = HERE.parent / "expanded-projections"
    root.mkdir(exist_ok=True)
    lib = project(root, source)
    lib.write_text(source)
    lib.with_name("Threshold.antt").write_text((examples / "Threshold.antt").read_text())
    run("antt", "check", "--step-limit", str(bootstrap.REPLAY_STEPS), root, env=env)
    return bootstrap.proof_names(root, CLAIMS)


def extend(root, evaluator, client, env):
    """Check a separate proof project with no intermediate arena snapshots."""
    initial_source = evaluator.lib.read_text().split("abbrev heap : A.Heap", 1)[0]
    source = IMPORTS + initial_source
    source += certificate(evaluator.program, evaluator.table) + bootstrap.REFINEMENT
    source += correspondence.certificate(evaluator.program, evaluator.table)
    return finish(root / "chain", source, client.program, client.trees, env)


def main():
    out = MIR.parent / "out/chain"
    out.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=out))
    print(root, flush=True)
    cache = str(root / "cache")
    env = dict(os.environ, ANTT_CACHE_DIR=cache)
    entries, client = bootstrap.module(root / "client",
        HERE.parent / "expanded-projections/memory.word", False)
    proof = root / "proof"
    lib = projections.build(proof, env, IMPORTS, "")
    claims = finish(proof, lib.read_text(), entries, bootstrap.inputs(client, env), env)
    recheck(cache, [proof], include=claims, step_limit=bootstrap.REPLAY_STEPS, axiom_free=True)


if __name__ == "__main__":
    main()
