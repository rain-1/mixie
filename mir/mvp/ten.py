"""Check the ten original or DP-optimized Rattle tables and compare them to the Scheme originals."""
import argparse
import itertools
import math
import os
import subprocess
import tempfile
from collections import Counter

import backend
import bootstrap
import reflect
import tree_machine
from compile import HEADER, MIR, function_table, project, run
from frontend import need
from stage import reject

HERE = MIR / "ten"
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


def table_module(dp):
    """Share the exact input definitions and near-miss test across both workflows."""
    pre = HEADER + "use Mixer.TenInputs as T\nuse Mixer.Ten as Proof\nuse Mixer.TenExamples as Examples\n"
    pre += "from Prim.Native.Nat use ℕ\n"
    if dp:
        pre += "use Mixer.DP as DP\nuse Mixer.DPTen as Fast\nuse Mixer.DPInstall as Install\n"
    tables = []
    for name in SHARED:
        text = (HERE / f"{name}.mir").read_text()
        pre += f"""
abbrev {name} : List Function
{name} = {text}
pub source-{name} : {name} ≡ T.{name}
source-{name} = refl
"""
        if dp:
            pre += f"""
pub ready-{name} : T.Ready {name}
ready-{name} = rw source-{name} T.{name}-input

abbrev fast-{name} : List Function
fast-{name} = Install.optimize {name} ready-{name}
"""
        tables.append(name)
    if dp:
        # Same call graph and same DP proposal as paths, wrong algebra.
        near = (HERE / "paths.mir").read_text().replace("(add wrapping)", "(mul wrapping)")
        pre += f"""
abbrev near : List Function
near = {near}
pub refused : (DP.propose near ≡ DP.propose paths) × (Install.accepted near ≡ std.Bool.false) ×
    ((r : T.Ready near) → Install.optimize near r ≡ near) × T.Ready near
refused = (refl, refl, λ r. Install.fallback near r refl,
    record {{ program = T.program near; parsed = refl; valid = refl; fed = refl; exact = refl }})
"""
    outputs = [f"fast-{name}" if dp else name for name in tables]
    pre += f"""
abbrev pub originals : List (List Body)
originals = map (λ fs. map (λ f. f.body) fs) [ {', '.join(tables)} ]

abbrev programs : List (List Function)
programs = [ {', '.join(outputs)} ]

abbrev pub bodies : List (List Body)
bodies = map (λ fs. map (λ f. f.body) fs) programs

abbrev pub layouts : List (List ℕ)
layouts = map (λ fs. map (λ p. p.0) (T.program fs)) programs
"""
    return pre, tables


def quick_check(dest):
    """Check the installed terms in place, without normalizing or publishing code."""
    pre, tables = table_module(True)
    for name in tables:
        pre += f"""
pub preview-{name} : Install.Installed {name} fast-{name}
preview-{name} = Install.checked {name} ready-{name} refl
"""
    dest.mkdir(parents=True, exist_ok=True)
    lib = project(dest, pre)
    lib.write_text(pre)
    # This cache may contain failed drafts. Never pass it to the release verifier.
    env = dict(os.environ, ANTT_CACHE_DIR=str(dest / "cache"))
    result = subprocess.run(["antt", "check", "--step-limit", str(reflect.LIMIT), lib.parent], env=env)
    if result.returncode:
        raise SystemExit(result.returncode)
    print(f"Development check passed for {len(tables)} tables. "
          "Run make -C mir ten-dp for fresh kernel replay, export and native tests.")


def check_tables(env, dest, dp):
    pre, tables = table_module(dp)
    # Keep the draft and deliberately rejected module out of the
    # published kernel cache. Only the complete certificates go there.
    with tempfile.TemporaryDirectory() as cache:
        probe = dict(env, ANTT_CACHE_DIR=cache)
        lib = reflect.prepare(dest, pre, probe)
        trees = backend.decode(reflect.normal(lib, "bodies", probe))
        originals = backend.decode(reflect.normal(lib, "originals", probe)) if dp else trees
        layouts = backend.decode(reflect.normal(lib, "layouts", probe))
        reject(pre, "(constant (int u64) 26)", "(constant (int u64) 27)", "source-decode-digits", probe)
    text = pre
    programs = {}
    for name, tree, slots in zip(tables, trees, layouts, strict=True):
        need(len(tree) == 1, f"invalid function count for {name}")
        need(len(slots) == 1, f"invalid local layout for {name}")
        layout = [(int(slots[0]), None)]
        programs[name] = layout, tree
        text += function_table(layout, tree).replace("output", "printed-" + name)
        expected = f"DP.propose {name}" if dp else f"T.{name}"
        text += f"pub exact-{name} : printed-{name} ≡ {expected}\nexact-{name} = refl\n"
        if dp:
            text += f"""
pub installed-{name} : Install.Installed {name} printed-{name}
installed-{name} = rw exact-{name} (Install.checked {name} ready-{name} refl)
"""
    if dp:
        with tempfile.TemporaryDirectory() as cache:
            reject(text, "(assign 12 (operand (copy 9)))", "(assign 12 (operand (copy 16)))",
                   "exact-nonadjacent", dict(env, ANTT_CACHE_DIR=cache))
    lib.write_text(text)
    reflect.check(lib, env)
    claims = bootstrap.proof_names(dest, [prefix + n for prefix in ("source-", "exact-") for n in tables])
    claims += [f"Mixer.TenInputs.{n}-input" for n in tables]
    claims += [f"Mixer.Ten.{n}" for n in tables]
    claims += [f"Mixer.TenExamples.{n}" for n in tables]
    claims += ["Mixer.TenExamples.overflow", "Mixer.TenFits.enough"]
    claims += ["Mixer.Ten.arrays", "Mixer.TenBounds.array", "Mixer.TenBounds.grid",
               "Mixer.TenGrid.checked", "Mixer.TenGrid.enumeration", "Mixer.TenRun.checked"]
    if dp:
        claims += bootstrap.proof_names(dest, ["refused"] + [f"installed-{n}" for n in tables])
        claims += ["Mixer.DPInstall.checked", "Mixer.DPInstall.fallback"]
        claims += [f"Mixer.DPTen.{name}" for name in tables]
        claims += ["Mixer.DPTen.arrays", "Mixer.DPLaw.same", "Mixer.DPLaw.transfer",
                   "Mixer.DPLaw.array", "Mixer.DPLaw.grid", "Mixer.DPProof.array",
                   "Mixer.DPProof.grid", "Mixer.DPProof.scans", "Mixer.DPProof.rows",
                   "Mixer.DPArrayRun.checked", "Mixer.DPGridRun.checked"]
    flags = [item for name in claims for item in ("--show", name)]
    output = run("antt-core", "--kernel", "both", "--allow-native-ext", "nat,char,string",
                 "-j", "2", *flags, env["ANTT_CACHE_DIR"], env=env)
    closures = [line for line in output.splitlines() if line.startswith("-- it rests on ")]
    need(len(closures) == len(claims) and all(line.endswith("; axioms: none") for line in closures),
         "missing theorem or axiom in the proof dependencies")
    print(f"Both kernels checked {len(claims)} axiom-free conclusions.", flush=True)
    return programs, dict(zip(tables, originals, strict=True))


def stress(name, fn, arena):
    if name in GRIDS:
        for x in range(41):
            y = 40 - x
            expected = math.comb(x + y, x) if name == "paths" else sum(
                math.comb(x, k) * math.comb(y, k) * 2**k for k in range(min(x, y) + 1))
            before = bytes(arena)
            need(fn(arena, x, y) == expected and bytes(arena) == before, f"{name} boundary {x},{y}")
        return
    if name in ("nonadjacent", "decode-digits"):
        n = 65536 if name == "nonadjacent" else 90
        arena[:n] = [1] * n
        before = bytes(arena)
        expected = 32768 if name == "nonadjacent" else 4660046610375530309
        need(fn(arena, 0, n) == expected and bytes(arena) == before, f"{name} length {n}")


def measure(name, source, target, expected):
    """Count executed MIR statements on the shared workload, outside the proof."""
    xs = SHARED[name]
    x, y = xs if name in GRIDS else (0, len(xs))
    before, after = Counter(), Counter()
    for table, stats in ((source, before), (target, after)):
        run_mir = tree_machine.interpreter(table, counts=stats)
        need(run_mir(xs, x, y) == expected, f"interpreter disagreement for {name}")
    need(before["call"] and not after["call"], f"expected recursion elimination for {name}")
    need(after.total() < before.total(), f"no work reduction for {name}")
    return f'   statements {before.total():,} → {after.total():,}   calls {before["call"]:,} → 0'


def compare(programs, originals, out, dp):
    inputs = [(name, xs) for name in SHARED for xs in cases(name)]
    answers = iter(original(inputs))
    arena = (bootstrap.Word * 65536)()
    for name, rows in itertools.groupby(inputs, key=lambda row: row[0]):
        dest = out / name
        dest.mkdir(exist_ok=True)
        if dp:
            table = function_table(*programs[name]).split("output = ", 1)[1]
            (dest / "optimized.mir").write_text(table.strip() + "\n")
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
        work = measure(name, originals[name], programs[name][1], result) if dp else ""
        print(f"{name:20} {number:5} cases   shared input result {result:,}{work}")
        if dp:
            stress(name, fn, arena)
    if dp:
        print("Passed 82 grid boundary cases, a full arena scan and a 90-digit decoding.")
    need(next(answers, None) is None, "extra reference answers")
    print(f"All {len(inputs):,} native runs matched the original Scheme functions with unchanged memory.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dp", action="store_true", help="derive and verify rolling DP programs")
    mode.add_argument("--check", action="store_true", help="cached development check of DP installation")
    args = parser.parse_args()
    if args.check:
        quick_check(MIR.parent / "out/ten-check")
        return
    dp = args.dp
    out = MIR.parent / "out" / ("ten-dp" if dp else "ten")
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as cache:
        programs, originals = check_tables(dict(os.environ, ANTT_CACHE_DIR=cache), out, dp)
    compare(programs, originals, out, dp)


if __name__ == "__main__":
    main()
