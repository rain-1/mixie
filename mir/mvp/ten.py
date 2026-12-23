"""Check the ten unoptimized Rattle tables and compare them to the Scheme originals."""
import itertools
import os
import tempfile

import backend
import bootstrap
import reflect
from compile import HEADER, MIR, function_table, run
from frontend import need
from stage import reject

HERE = MIR / "ten"
OUT = MIR.parent / "out/ten"
GRIDS = {"paths", "delannoy"}
# Shared-size inputs from challenges/manifest.ss and challenges/inputs.ss.
SHARED = {
    "nonadjacent": (1,) * 16,
    "stair-cost": (1,) * 16,
    "take-ends-of-pair": tuple(range(64, 49, -1)),
    "segment-products": tuple(range(1, 15)),
    "pair-or-pay": tuple(i % 2 for i in range(15)),
    "broken-bridge": (0,) * 16,
    "tilings-with-holes": (0,) * 15,
    "decode-digits": (1,) * 15,
    "paths": (8, 8),
    "delannoy": (6, 6),
}


def cases(name):
    if name in GRIDS:
        yield from itertools.product(range(8), repeat=2)
    else:
        if name in ("broken-bridge", "tilings-with-holes"):
            alphabet, limit = (0, 1), 9
        elif name == "decode-digits":
            alphabet, limit = (0, 1, 2, 6, 7), 5
        else:
            alphabet, limit = (0, 1, 4, 9), 5
        for n in range(limit + 1):
            yield from itertools.product(alphabet, repeat=n)
        yield (1,) * 19
    yield SHARED[name]


def original(inputs):
    local = MIR.parent / ".tools/chez/usr"
    boot = next(local.glob("lib/csv*/*/scheme.boot"), None)
    chez = [local / "bin/chezscheme", "-b", boot] if boot else ["chezscheme"]
    requests = "".join(f"({name} {' '.join(map(str, xs))})\n" for name, xs in inputs)
    return list(map(int, run(*chez, "--script", HERE / "reference.ss", input=requests, cwd=MIR.parent).split()))


def check_tables(env):
    # First compare each checked-in .mir with the exact AnTT table.
    # Then round-trip the normal-form printer before rendering native code.
    pre = HEADER + "use Mixer.TenInputs as T\nuse Mixer.Ten as Proof\nuse Mixer.TenExamples as Examples\n"
    tables = []
    for name in SHARED:
        text = (HERE / f"{name}.mir").read_text()
        pre += f"""
abbrev {name} : List Function
{name} = {text}
pub source-{name} : {name} ≡ T.{name}
source-{name} = refl
"""
        tables.append(name)
    pre += f"""
abbrev pub bodies : List (List Body)
bodies = map (λ fs. map (λ f. f.body) fs) [ {', '.join(tables)} ]
"""
    # Keep the draft and deliberately rejected module out of the
    # published kernel cache. Only the complete certificates go there.
    with tempfile.TemporaryDirectory() as cache:
        probe = dict(env, ANTT_CACHE_DIR=cache)
        lib = reflect.prepare(OUT, pre, probe)
        trees = backend.decode(reflect.normal(lib, "bodies", probe))
        reject(pre, "(constant (int u64) 26)", "(constant (int u64) 27)", "source-decode-digits", probe)
    text = pre
    programs = {}
    for name, tree in zip(tables, trees, strict=True):
        need(len(tree) == 1, f"invalid function count for {name}")
        layout = [(7 if name in GRIDS else 11, None)]
        programs[name] = layout, tree
        text += function_table(layout, tree).replace("output", "printed-" + name)
        text += f"pub exact-{name} : printed-{name} ≡ T.{name}\nexact-{name} = refl\n"
    lib.write_text(text)
    reflect.check(lib, env)
    claims = bootstrap.proof_names(OUT, [prefix + n for prefix in ("source-", "exact-") for n in tables])
    claims += [f"Mixer.TenInputs.{n}-input" for n in tables]
    claims += [f"Mixer.Ten.{n}" for n in tables]
    claims += [f"Mixer.TenExamples.{n}" for n in tables]
    claims += ["Mixer.TenExamples.overflow", "Mixer.TenFits.enough"]
    claims += ["Mixer.Ten.arrays", "Mixer.TenBounds.array", "Mixer.TenBounds.grid",
               "Mixer.TenGrid.checked", "Mixer.TenGrid.enumeration", "Mixer.TenRun.checked"]
    flags = [item for name in claims for item in ("--show", name)]
    output = run("antt-core", "--kernel", "both", "--allow-native-ext", "nat,char,string",
                 "-j", "2", *flags, env["ANTT_CACHE_DIR"], env=env)
    closures = [line for line in output.splitlines() if line.startswith("-- it rests on ")]
    need(len(closures) == len(claims) and all(line.endswith("; axioms: none") for line in closures),
         "missing theorem or axiom in the proof dependencies")
    print(f"Both kernels checked {len(claims)} axiom-free conclusions.", flush=True)
    return programs


def compare(programs):
    inputs = [(name, xs) for name in SHARED for xs in cases(name)]
    answers = iter(original(inputs))
    arena = (bootstrap.Word * 65536)()
    for name, rows in itertools.groupby(inputs, key=lambda row: row[0]):
        dest = OUT / name
        dest.mkdir(exist_ok=True)
        fn = bootstrap.native(dest, *programs[name])
        for number, (_, xs) in enumerate(rows, 1):
            if name in GRIDS:
                x, y = xs
            else:
                y = len(xs)
                x = (0, 127, 65536 - y)[number % 3]
                arena[x:x + y] = xs
            before = bytes(arena)
            result = fn(arena, x, y)
            expected = next(answers)
            need(result == expected, f"{name}{xs} returned {result}, expected {expected}")
            need(bytes(arena) == before, f"{name} changed memory")
        print(f"{name:20} {number:5} cases   shared input result {result:,}")
    need(next(answers, None) is None, "extra reference answers")
    print(f"All {len(inputs):,} native runs matched the original Scheme functions with unchanged memory.")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as cache:
        programs = check_tables(dict(os.environ, ANTT_CACHE_DIR=cache))
    compare(programs)


if __name__ == "__main__":
    main()
