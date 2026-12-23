"""Rebuild the expanded optimizer from its own returned image, then run all ten clients."""
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "mvp"))
import abstract as ai
import backend
import bootstrap
import reflect
from compile import MIR, run
from frontend import encode, need, parse
from ten_cases import Array, CASES
from recipes import bank
from bank_audit import audit

NAMES = [k for k in CASES if k != "bandwidth-blocks"]
OUT = MIR.parent / "out/expanded"
BANK = 16384


def sources():
    # Keep Combined helper slots 1..14. Only slot zero is replaced.
    stubs = [f"slot{i}" for i in range(1, 13)] + ["analyze", "stairs"]
    text = (HERE / "entry.word").read_text()
    functions = parse(text + "".join(f"\ndef {s}(x,y):\n    return 0\n" for s in stubs))
    slots, entry = functions[0]
    head = f"({slots}, {encode(bootstrap.arena(entry))})"
    analyzer = reflect.module((MIR / "mvp/analyze.word").read_text())
    images = [f"Codec.encode (T.program ({expr}))" for k in NAMES
              for expr in (f"T.{k}", f"D.optimize T.{k} T.{k}-input")]
    plans = [f"schedule (T.program T.{k})" for k in NAMES]
    return ai.PRE + f"""use Mixer.TenInputs as T
use Mixer.DP as DP
from std.Bool use false
use Mixer.DPInstall as D
use Mixer.Combined as J
from std.List use tail
abbrev schedule : Pipeline.Module → ℕ
schedule [ (_, code) ] = elim (DP.analyze code) [
    DP.suffix ↦ 1 | DP.grid false ↦ 2 | DP.grid true ↦ 3 | DP.decline ↦ 0 ]
schedule _ = 0
abbrev pub plans : List ℕ
plans = [ {', '.join(plans)} ]
abbrev source : Pipeline.Module
source = {head} ∷ tail (T.program (J.assemble (Pipeline.compiled {analyzer})))
abbrev pub images : List Codec.Stream
images = [ {', '.join(images)} ]
""" + ai.SOURCE


def build(root, env):
    src = sources()
    lib = reflect.prepare(root / "inputs", src, env)
    images = backend.decode(reflect.normal(lib, "images", env))
    images = [list(map(int, row)) for row in images]
    plans = list(map(int, backend.decode(reflect.normal(lib, "plans", env))))
    seed = list(map(int, backend.decode(reflect.normal(lib, "image", env))))
    print("Seed words", len(seed), flush=True)
    seed_input = src + reflect.returned(seed) + "pub self-input : returned ≡ image\nself-input = refl\n"
    seed_fn = ai.build(root / "seed", seed_input, env, verify=False)
    fixed = ai.optimize(seed_fn, seed, 3)[0]
    need(seed != fixed, "expected a first-generation change")
    print("Branches", seed.count(1), fixed.count(1), flush=True)
    (root / "generations.json").write_text(json.dumps({"seed": seed, "rebuilt": fixed}))
    proof = src + reflect.returned(seed).replace("returned", "supplied")
    proof += "pub fed : supplied ≡ image\nfed = refl\nabbrev budget : ℕ\nbudget = 3\n"
    engine = ai.build(root / "rebuilt", proof + reflect.returned(fixed), env, fixed=True)
    rebuilt = root / "rebuilt/src/Lib.antt"
    imports, theorem = (HERE / "Reuse.antt").read_text().split("\n\n", 1)
    rebuilt.write_text(imports + "\n" + rebuilt.read_text() + "\n" + theorem)
    reflect.check(rebuilt, env)
    need(ai.optimize(engine, fixed, 3)[0] == fixed, "second generation changed")
    return engine, images, plans


def exercise(engine, images, plans):
    audit(engine, images, plans)
    sources = images[::2]
    data = bank(sources, plans)
    arena = (bootstrap.Word * 65536)()
    arena[BANK:BANK + len(data)] = data
    results = {}
    for name, source, expected, plan in zip(NAMES, sources, images[1::2], plans, strict=True):
        arena[BANK - 1] = plan
        arena[0] = len(expected)
        arena[1:1+len(source)] = source
        before = bytes(arena)
        cursor = engine(arena, len(source), 3)
        need(cursor == 65536 - len(expected), f"bad cursor for {name}")
        need(bytes(arena)[:8*cursor] == before[:8*cursor], f"stray write for {name}")
        result = arena[cursor:]
        need(result == expected, f"wrong output for {name}")
        results[name] = result

        # A stale valid previous output must never turn a miss into a hit.
        def refuse(budget=3):
            old = bytes(arena)
            need(engine(arena, len(source), budget) == 0 and bytes(arena) == old,
                 f"unsound refusal on {name}")
        refuse(17)
        arena[0] -= 1
        refuse()
        arena[0] += 1
        for pos in range(1, len(source) + 1):
            arena[pos] ^= 1
            refuse()
            arena[pos] ^= 1
        print(f"{name}: {len(source)} → {len(result)} words, low bit flipped separately in every source word and refused",
              flush=True)
    return results


def certify(root, env, results):
    text = ai.PRE + """use Mixer.TenInputs as T
use Mixer.DPInstall as D
"""
    for name, result in results.items():
        text += reflect.returned(result).replace("returned", f"words-{name}")
        text += f"""
pub linked-{name} : AI.load words-{name} ≡ D.optimize T.{name} T.{name}-input
linked-{name} = refl
pub installed-{name} : D.Installed T.{name} (AI.load words-{name})
installed-{name} = rw linked-{name} (D.checked T.{name} T.{name}-input refl)
"""
    text += "abbrev pub bodies : List (List Body)\nbodies = [ " + ", ".join(
        f"map (λ f. f.body) (AI.load words-{k})" for k in results) + " ]\n"
    dest = root / "clients"
    lib = reflect.prepare(dest, text, env)
    trees = backend.decode(reflect.normal(lib, "bodies", env))
    for (name, result), table in zip(results.items(), trees, strict=True):
        folder = dest / name
        folder.mkdir(exist_ok=True)
        fn = bootstrap.native(folder, [(result[-2] - 8, None)], table)
        case = CASES[name]
        mem = (bootstrap.Word * 65536)()
        if isinstance(case, Array):
            x, y = 127, len(case.shared)
            mem[x:x+y] = case.shared
        else:
            x, y = case.shared
        old = bytes(mem)
        need(fn(mem, x, y) == case.answer and bytes(mem) == old, f"client execution {name}")
    claims = bootstrap.proof_names(root / "seed", ["self-input", "exact"])
    claims += bootstrap.proof_names(dest, [f"installed-{n}" for n in results])
    claims += bootstrap.proof_names(root / "rebuilt", ["optimized", "same-states", "fixed", "reusable"])
    flags = [arg for claim in claims for arg in ("--show", claim)]
    report = run("antt-core", "--kernel", "both", "--allow-native-ext", "nat,char,string",
                 "--step-limit", str(reflect.LIMIT), "-j", "3", *flags, env["ANTT_CACHE_DIR"], env=env)
    deps = [s for s in report.splitlines() if s.startswith("-- it rests on ")]
    need("passed" in report and len(deps) == len(claims) and
         all(s.endswith("; axioms: none") for s in deps), "missing axiom-free replay")
    (root / "kernels.txt").write_text(report)
    (root / "returned.json").write_text(json.dumps(results))
    print(f"Both kernels checked {len(claims)} named conclusions with no axioms.")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=OUT))
    print(root, flush=True)
    env = dict(os.environ, ANTT_CACHE_DIR=str(root / "cache"))
    certify(root, env, exercise(*build(root, env)))
