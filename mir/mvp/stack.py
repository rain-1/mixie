"""Bootstrap the executable MIR importer, then optimize and restore local layouts."""
import argparse
import os
import tempfile
from pathlib import Path

import abstract as ai
import backend
import bootstrap
import mir_front as front
import reflect
from compile import HERE, MIR, recheck
from frontend import need
from stage import reject

ROOT = MIR.parent / "out/stack"
PRE = """use Mixer.MIRLayout as Layout
use Mixer.MIRWire as Wire
""" + front.IMPORTS + ai.PRE
WIRE = """
abbrev original : List Function
original = Layout.lower raw

pub restored : Layout.restore raw original ≡ raw
restored = refl

abbrev pub wire : Codec.Stream
wire = Wire.encode original
""" + front.READ + ai.SOURCE

FINAL = """
pub layout : Layout.Check budget raw output
layout = record { roundtrip = restored; candidate = matches; commute = refl }

abbrev pub installed : List Function
installed = Layout.restore raw output

pub correct-layout : Same raw installed
correct-layout = Layout.correct budget raw output layout

pub runs-layout : (a b : State) →
    (Steps (link raw) a b → Steps (link installed) a b) ×
    (Steps (link installed) a b → Steps (link raw) a b)
runs-layout = Layout.runs budget raw output layout

abbrev pub installed-bodies : List Body
installed-bodies = map (λ f. f.body) installed

abbrev pub installed-types : List (List Ty)
installed-types = map (λ f. f.variables) installed
"""


def invoke(fn, wire):
    need(0 < len(wire) <= 30000, "MIR event capacity exceeded")
    buf = (bootstrap.Word * 65536)()
    buf[:len(wire)] = wire
    start = fn(buf, len(wire), 0)
    need(32768 <= start < 65536 and buf[:len(wire)] == wire, "importer failed")
    return buf[start:]


def import_limits(fn):
    """Exercise exact capacities and refusals on the GCC implementation."""
    # A function returning local 1 occupies 12 output words. Replacing
    # the local with a full-width constant adds exactly one output word.
    local = [11, 2, 6, 0, 1, 0]
    literal = [11, 2, 6, 1, 2**64 - 1, 0]
    local_out = [0, 19, 9, 9, 6, 8, 8, 7, 8, 3, 8, 5]
    literal_out = [0, 19, 9, 2**32 + 7, 2**32 + 7, 7, 8, 8, 7, 8, 3, 8, 5]
    buf = (bootstrap.Word * 65536)(*([2**64 - 1] * 65536))

    def check(events, expected):
        buf[:len(events)] = events
        start = fn(buf, len(events), 0)
        need(start == 65536 - len(expected) and buf[start:] == expected, "wrong boundary output")
        need(buf[:len(events)] == events and buf[30000] == start and buf[30001] == 0,
             "importer damaged input or cursor at capacity")

    full = literal_out * 8 + local_out * 2722
    need(len(full) == 32768, "incorrect output boundary fixture")
    check(local * 2722 + literal * 8, full)
    # Reuse the dirty arena with exactly 30,000 events. The first
    # function contains 1,302 guarded remainder operations.
    rem = [2, 3, 34, 0, 2, 1, 0, 8, 0, 3, 1, 1, 1, 0, 0, 2, 1, 24, 0, 1, 0, 2, 0]
    rem_out = [12, 9, 9, 6, 10, 6, 8, 3]
    events = local[:2] + rem * 1302 + local[2:] + local * 8
    need(len(events) == 30000, "incorrect event boundary fixture")
    check(events, local_out * 8 + local_out[:-2] + rem_out * 1302 + local_out[-2:])
    need(fn(buf, 30001, 0) == 0, "accepted an oversized input")
    overflow = local * 2721 + literal * 9
    buf[:len(overflow)] = overflow
    need(fn(buf, len(overflow), 0) == 0 and buf[30001] == 1 and buf[30000] == 32768,
         "failed to signal one-word output overflow")
    need(buf[:len(overflow)] == overflow, "overflow damaged input")


def export(lib, env):
    bodies = backend.decode(reflect.normal(lib, "installed-bodies", env))
    types = backend.decode(reflect.normal(lib, "installed-types", env))
    records = []
    for ts, body in zip(types, bodies, strict=True):
        decl = backend.term(ts).replace("bool", "Ty.bool")
        records.append("record { generics = record { parameter_count = 0; terms = [] }; "
                       "parameters = [ raw_pointer, int u64, int u64 ]; result = int u64; "
                       f"variables = {decl}; body = {backend.term(body)} }}")
    return "[\n  " + ",\n  ".join(records) + "\n]"


def run(root, env, clients, fuel, *, imports="", combined=False):
    projects = []
    names = ["Mixer.MIRLayout.inverse", "Mixer.MIRLayout.runs", "Mixer.MIREmit.emit",
             "Mixer.MIRRetry.decide", "Mixer.MIRRetry.exhaust", "Mixer.MIRSkip.skip-tree",
             "Mixer.MIRSearch.correct", "Mixer.MIRSearch.states"]

    def compile_table(name, text, **kwargs):
        dest = root / name
        fn = ai.build(dest, text, env, **kwargs)
        projects.append(dest)
        if name not in ("import", "analyze") and not name.endswith("-seed"):
            names.extend(bootstrap.proof_names(dest, ["sent", "fed", "imported", "restored"]))
        return fn

    def seed(name, path=None):
        code = (path or HERE / (name + ".word")).read_text()
        text, image = ai.prepare(root, name, code, env)
        fn = compile_table(name, text + "abbrev returned : Codec.Stream\nreturned = image\n", verify=False)
        return fn, image, front.table(root / name)

    def import_table(name, expression, fn):
        text = PRE + imports + "abbrev raw : List Function\nraw = " + expression + "\n" + WIRE
        lib = reflect.prepare(root / (name + "-wire"), text, env)
        wire = list(map(int, backend.decode(reflect.normal(lib, "wire", env))))
        result = invoke(fn, wire)
        text += reflect.returned(wire).replace("returned", "events")
        text += "pub sent : events ≡ wire\nsent = refl\n"
        text += reflect.returned(result).replace("returned", "supplied")
        text += "pub fed : supplied ≡ image\nfed = refl\n" + front.ADMIT
        lib.write_text(text)
        reflect.check(lib, env)
        print(f"{name}: {len(wire)} MIR event words → {len(result)} program words", flush=True)
        return text, result, wire

    def optimize(name, fn, text, image, budget, analyzer=False):
        # Tags 1, 2 and 4 are branch, break and loop. Only tag 5 ends
        # a function. The kernel checks the proposed shape on the source.
        if not any(t in image for t in (1, 2, 4)):
            count = image.count(5)
            witness = "(tt, " * count + "tt" + ")" * count
            text = "use Mixer.TransferMain as Main\n" + text
            text += f"\npub straight : Main.Linear source\nstraight = {witness}\n"
            print(f"{name}: straight-line execution theorem applies", flush=True)
        elif name not in ("importer", "analyzer"):
            # Two callers per nested split. The frame guard permits
            # at most 125 levels. Compute eligibility from the source
            # alone before invoking the optimizer.
            extra = 2 * min(image.count(1), 125)
            text = "use Mixer.ForkTree as Tree\nfrom std.Bool use Bool\n" + text
            text += f"\nabbrev recursive-fit : Bool\nrecursive-fit = Tree.tables source {extra}\n"
            probe = reflect.prepare(root / (name + "-fit"), text, env)
            if reflect.normal(probe, "recursive-fit", env).strip() == "true":
                text += f"\npub forks : Tree.tables source {extra} ≡ true\nforks = refl\n"
                print(f"{name}: structural branch theorem applies", flush=True)
        result, rounds, misses = ai.optimize(fn, image, budget)
        if name == "mixed":
            expected = (3, 0, 1) if budget == 0 else (1, 2, 0)
            need((result.count(1), rounds, misses) == expected, "wrong nested loop result")
        text += f"abbrev budget : ℕ\nbudget = {budget}\n" + reflect.returned(result)
        built = compile_table(name, text, mir=True, fixed=analyzer, analyzer=analyzer)
        dest = root / name
        names.extend(bootstrap.proof_names(dest, ["mir-correct", "mir-runs", "checked", "one-bit"]))
        if analyzer:
            names.extend(bootstrap.proof_names(dest, ["fixed", "emit-link", "skip-link", "retry-link", "frame-contracts"]))
        print(f"{name}: {image.count(1)} → {result.count(1)} branches, "
              f"{rounds} trials, {misses} fallbacks", flush=True)
        return built

    importer, expected, table = seed("import")
    text, image, events = import_table("rebuilt", table, importer)
    need(expected == image, "importer failed to reproduce its image")
    rebuilt = compile_table("rebuilt", text + "abbrev returned : Codec.Stream\nreturned = supplied\n",
                            verify=False)
    need(invoke(rebuilt, events) == image, "second-generation importer disagrees")
    analyzer, expected, table = seed("analyze")
    text, image, events = import_table("analyzer", table, rebuilt)
    need(expected == image, "analyzer changed on import")
    engine = optimize("analyzer", analyzer, text, image, 3, True)
    # The rebuilt optimizer also optimizes the importer, which must still
    # read the exact same event stream for the analyzer.
    text, image, _ = import_table("importer", front.table(root / "rebuilt"), rebuilt)
    optimized = optimize("importer", engine, text, image, 3)
    need(invoke(optimized, events) == expected, "optimized importer changed the analyzer")
    cases = {"relocated": (HERE / "abstract/relocated.mir").read_text(),
             "recursive": (HERE / "abstract/recursive.mir").read_text(),
             "linear": (HERE / "abstract/linear.mir").read_text()}
    if clients:
        cases = clients
    else:
        for producer in (importer, rebuilt, optimized):
            import_limits(producer)
        print("All three importers passed both capacity and overflow tests.", flush=True)
        for name in ("nested", "retry", "early", "mixed"):
            _, _, cases[name] = seed(name + "-seed", HERE / f"abstract/{name}.word")
        _, ops, cases["operators"] = seed("ops-seed", HERE / "abstract/operators.word")
    if combined:
        # Keep a copy of the raw table. Its own code is the first
        # input to the new entry, including the recurrence matcher.
        imports += "use Mixer.Combined as Together\n"
        cases = {**cases, "combined": "Together.assemble " + table}
    outputs = {}
    for name, expr in cases.items():
        text, image, _ = import_table(name, expr, optimized)
        if name == "operators":
            need(image == ops, "opcode round trip changed the program")
        producer = engine
        if combined and name == "combined":
            producer = compile_table("combined-raw", text +
                "abbrev returned : Codec.Stream\nreturned = supplied\n", verify=False)
        fn = optimize(name, producer, text, image, fuel)
        lib = root / name / "src/Lib.antt"
        text = lib.read_text() + FINAL
        lib.write_text(text)
        reflect.check(lib, env)
        out = export(lib, env)
        text += "\npub exported : installed ≡ " + out + "\nexported = refl\n"
        lib.write_text(text)
        reflect.check(lib, env)
        outputs[name] = out
        names.extend(bootstrap.proof_names(root / name, ["exported", "correct-layout", "runs-layout"]))
        if name == "retry":
            for x, expected in [(0, 2), (1, 5), (3, 29)]:
                need(fn((bootstrap.Word * 65536)(), x, 2) == expected, "stale speculative branch")
            need(ai.optimize(engine, image, 1) == (image, 1, 1), "one-trial rollback failed")
            stable, trials, misses = ai.optimize(engine, image, 2)
            need((trials, misses) == (2, 0) and stable.count(1) == 1, "wrong retry result")
        if name == "mixed":
            for x, y, expected in [(0, 3, 4), (1, 3, 2), (5, 2, 0), (2, 0, 0)]:
                mem = (bootstrap.Word * 65536)()
                need(fn(mem, x, y) == expected and mem[0] == 0, "nested fold or break was lost")
        if name == "early":
            mem = (bootstrap.Word * 65536)()
            need(fn(mem, 7, 9) == 7 and mem[0] == 0, "dead suffix was executed")
        if name == "relocated":
            mem = (bootstrap.Word * 65536)()
            need(fn(mem, 263, 41) == 42 and mem[7] == 42, "wrong canonical execution")
            need("cond " not in out and "assign 5 (binary eq" in out and "(copy 6)) (copy 4)" in out,
                 "lost original layout")
    recheck(env["ANTT_CACHE_DIR"], projects, include=names, step_limit=reflect.LIMIT)
    if not clients:
        bad = (root / "relocated/src/Lib.antt").read_text()
        reject(bad, "events = [ ", "events = [ 99, ", "sent", env)
        reject(bad, "supplied = [ ", "supplied = [ 99, ", "fed", env)
        reject(text, "exported : installed ≡ [", "exported : installed ≡ [ make 0 skip,", "exported", env)
    for name, out in outputs.items():
        (root / name / "optimized.mir").write_text(out + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--budget", type=int, default=3, choices=range(17))
    args = parser.parse_args()
    source = args.source.read_text() if args.source else None
    if args.source:
        need(source.strip(), "empty client")
    root = ROOT / "custom" if args.source else ROOT
    root.mkdir(exist_ok=True, parents=True)
    for name in (["client"] if args.source else ["recursive", "relocated", "operators", "linear", "nested", "retry", "early", "mixed"]):
        (root / name / "optimized.mir").unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as cache:
        os.environ["ANTT_CACHE_DIR"] = cache
        run(root, os.environ, {"client": source} if source else None, args.budget)
