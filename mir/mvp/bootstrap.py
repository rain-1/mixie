"""Bootstrap the tree evaluator through the compiler that it produces."""
import argparse
import ctypes as ct
from dataclasses import dataclass, replace
import json
import os
import re
from pathlib import Path
import shutil
import tempfile

import correspondence
import backend
import image
from stage import reject, reject_proof
from tree_machine import interpreter
from compile import FLAGS, HEADER, HERE, MIR, certificate, function_table, project, recheck, run
from frontend import encode, need, parse

DEST = MIR.parent / "out/bootstrap"
Word = ct.c_uint64
LIMIT = 65536
ARG = 8


# Kernel reduction of the full M M M execution is more expensive
# than checking the input-independent refinement theorem.
REPLAY_STEPS = 125_000_000

IMPORTS = """use Mixer.StageMachine as B
use Mixer.StageCode as C
use Mixer.StageTrace as Trace
"""

REFINEMENT = """
abbrev pub table : B.Table
table = B.program output

pub matches : C.Exact table
matches = record { dynamic = refl; fixed = refl; eval = refl; test = refl; op = refl; allocate = refl }

pub universal : Trace.Refines table
universal = Trace.universal table matches

pub series : Trace.Projections table
series = Trace.projections table matches
"""


def proof_names(dest, names):
    lib = json.loads((dest / "antt-project.json").read_text())["name"]
    return [lib + "." + name for name in names]


def full_replay(seed, env):
    # A separate certificate deliberately has no snapshot, output root,
    # host-generated trace, or proposed output tree among its inputs.
    dest = DEST / "replay"
    dest.mkdir(exist_ok=True)
    source = HEADER + IMPORTS + correspondence.IMPORTS + """use Mixer.Stage as S
use Mixer.StageWitness as Witness
"""
    source += function_table(seed.program, seed.table) + REFINEMENT
    source += correspondence.certificate(seed.program, seed.table) + """
pub completed : Witness.Ran table
completed = refl

pub actual : Trace.Holds Witness.start (Witness.result table completed).0
    (Witness.result table completed).1.0 S.generator
actual = Witness.bootstrap table matches completed
"""
    source += correspondence.BOOT
    lib = project(dest, source)
    lib.write_text(source)
    run("antt", "check", "--step-limit", str(REPLAY_STEPS), lib.parent, env=env)
    return proof_names(dest, ["matches", "completed", "actual", "upstream", "linked", "sound"]) + [
        "Mixer.StageWitness.last-slot", "Mixer.StageWitness.full"]


def arena(block):
    """Use the wide mask for the evaluator's memory instructions only."""
    return tuple(replace(i, yes=arena(i.yes), no=arena(i.no),
                         callee=1 if i.opcode in (8, 9) else i.callee) for i in block)


def module(dest, path, wide):
    dest.mkdir(parents=True, exist_ok=True)
    text = path.read_text()
    program = parse(text)
    if wide:
        program = [(n, arena(code)) for n, code in program]
    inputs = ",\n  ".join(f"({n}, {encode(body)})" for n, body in program)
    source = HEADER + """use Mixer.Stage as S
use Mixer.StageWords as W
use Mixer.StageArena as A
from std.Option use none, some
from Prim.Native.Nat use ℕ
""" + f"""abbrev pub program : Pipeline.Module
program = [
  {inputs}
]

abbrev pub input : List Function
input = Pipeline.original program

abbrev pub bodies : List Body
bodies = map (λ f. (version blank f).body) input

abbrev pub roots : List S.Tree
roots = S.M ∷ W.interpreter ∷ map (λ a. W.encode a.1) program
"""
    lib = project(dest, text)
    lib.write_text(source)
    return program, lib


def normal(lib, name, env):
    return run("antt", "nf", "--whole", lib, name, env=env)


def native(dest, program, trees):
    (dest / "compiled.c").write_text(backend.native(trees, program))
    run(*FLAGS, "-fPIC", "-shared", dest / "compiled.c", "-o", dest / "mixie.so")
    entry = ct.CDLL(str(dest / "mixie.so")).compiled
    entry.argtypes = [ct.POINTER(Word), Word, Word]
    entry.restype = Word
    return entry


# This is a wire format, shared with the independent AnTT readback.
LEAVES = "arg here walkl walkr loopl loopr".split()
PRIMS = {"pair": 9, "wrap": 25, "rebuild": 41, "select": 57}
MAKERS = [("action", x) for x in [
    "move", ("math", ("add", "wrapping")), ("math", ("sub", "wrapping")),
    ("math", ("mul", "wrapping")), "modulo", ("math", "bit_and"), ("math", "bit_xor"),
    ("math", ("shr", "wrapping")), "fetch", "write", "invoke", "finish",
    ("test", "lt"), ("test", "le"), ("test", "eq"), ("test", "ne"),
]] + ["escape", "fork", "arms", "cycle"]


class Machine:
    def __init__(self, entry):
        self.entry = entry
        self.mem = (Word * LIMIT)()
        self.mem[0] = ARG + 1
        self.fields = []
        self.cache = {"arg": ARG}

    def pack(self, t):
        if t in self.cache:
            return self.cache[t]
        l = r = 0
        match t:
            case str():
                desc = LEAVES.index(t)
            case ("atom", ("fields", *data)):
                desc = 6 + 256 * len(self.fields)
                self.fields.append(tuple(data))
            case ("quote", a):
                desc, l = 7, self.pack(a)
            case ("branch", (kind, n), a, b):
                desc = {"form": 8, "symbol": 24}[kind] + 256 * int(n)
                l, r = self.pack(a), self.pack(b)
            case ("later", op, a, b):
                match op:
                    case ("label", n):
                        desc = 73 + 256 * int(n)
                    case ("build", k):
                        desc = 89 + 256 * MAKERS.index(k)
                    case _:
                        desc = PRIMS[op]
                l, r = self.pack(a), self.pack(b)
            case _:
                raise ValueError(f"unknown tree {t}")
        i = self.mem[0]
        need(i < LIMIT and 0 <= desc < 2**32, "tree exceeds arena format")
        self.mem[i] = desc | l << 32 | r << 48
        self.mem[0] = i + 1
        self.cache[t] = i
        return i

    def execute(self, p, x, s=0):
        self.mem[1] = s
        before = self.mem[0]
        live = self.mem[ARG:before]
        h = self.entry(self.mem, p, x)
        need(self.mem[0] >= before and self.mem[ARG:before] == live,
             "evaluator overwrote an immutable node")
        need(self.mem[0] <= LIMIT, "evaluator exhausted its arena")
        need(ARG <= h < self.mem[0], "invalid root")
        return h


def inputs(lib, env):
    printed = normal(lib, "roots", env)
    return backend.decode(printed.replace("S.", "").replace("Mixer.Words.", "").lower())


def snapshot(machine, handles):
    """Emit the reachable subgraph verbatim, retaining machine addresses."""
    seen = set()
    todo = list(handles)
    while todo:
        h = todo.pop()
        if h in seen:
            continue
        need(ARG <= h < machine.mem[0], "bad address in snapshot")
        seen.add(h)
        w = machine.mem[h]
        todo.extend(i for i in ((w >> 32) & 65535, w >> 48) if i)

    def cells(keys):
        if not keys:
            return "A.empty"
        k = len(keys) // 2
        h = keys[k]
        return f"(A.cell {h} {machine.mem[h]}\n {cells(keys[:k])} {cells(keys[k+1:])})"

    fields = ",\n  ".join("S.fields " + " ".join(map(backend.term, row)) for row in machine.fields)
    return f"""
abbrev heap : A.Heap
heap = record {{
  cells = {cells(sorted(seen))};
  payloads = [ {fields} ];
}}
"""


def handles(hs):
    return "[ " + ", ".join(map(str, hs)) + " ]"


def bootstrap(machine, trees):
    p, i, *ps = map(machine.pack, trees)
    b = machine.execute(p, p, p)
    g = machine.execute(b, p)
    c = machine.execute(b, i)
    fs = [machine.execute(c, x) for x in ps]
    heap = snapshot(machine, [p, i, b, g, c, *ps, *fs])
    observed = heap + f"""
abbrev pub generator : S.Tree
generator = elim (A.read 128 heap {b}) [ some x ↦ x | none ↦ S.arg ]

abbrev pub compiler : S.Tree
compiler = elim (A.read 128 heap {c}) [ some x ↦ x | none ↦ S.arg ]

abbrev returned : List ℕ
returned = {handles(fs)}

abbrev pub rebuilt : List Function
rebuilt = elim (A.rebuild program (A.results 128 heap returned)) [
    some xs ↦ xs | none ↦ [] ]

abbrev pub regenerated : List Body
regenerated = map (λ f. f.body) rebuilt

"""
    proof = f"""pub packed : A.results 128 heap {handles([p, i, *ps])} ≡ map some roots
packed = refl

pub booted : A.read 128 heap {b} ≡ some (S.interpret S.M S.M S.M)
booted = refl

pub projections : A.Projections generator
projections = A.projections 128 heap {b} generator refl booted

pub fixed : A.read 128 heap {g} ≡ some generator
fixed = refl

pub derives : A.read 128 heap {c} ≡ some (S.run generator W.interpreter)
derives = refl

pub genuine : A.read 128 heap {c} ≡ some W.generated
genuine = refl

pub works : (p : Pipeline.Module) → Pipeline.accepts p ≡ true
    → Same (Pipeline.original p) (Pipeline.load compiler p)
works = A.compiler 128 heap {c} compiler refl genuine

pub executed : A.results 128 heap returned ≡ A.expected compiler program
executed = refl

pub identical : A.rebuild program (A.results 128 heap returned) ≡ some output
identical = refl

pub validated : Same input output
validated = A.checked 128 heap {c} returned compiler program output
    refl genuine supported executed identical
"""
    return observed, proof


@dataclass
class Build:
    program: list
    table: list
    trees: list
    machine: Machine
    lib: Path
    snapshot_proof: tuple


def certify(dest, path, env, engine=None):
    wide = engine is None
    program, lib = module(dest, path, wide)
    trees = inputs(lib, env)
    if engine is None:
        seed = normal(lib, "bodies", env)
        (dest / "seed.mir").write_text(seed)
        engine = interpreter(backend.decode(seed))
    machine = Machine(engine)
    observed, proof = bootstrap(machine, trees)
    lib.write_text(lib.read_text() + observed)
    # This normal form comes only from the packed builder results.
    rebuilt = normal(lib, "regenerated", env)
    if wide:
        need(rebuilt == seed, "regenerated MIR differs from the direct seed")
    table = backend.decode(rebuilt)
    source = lib.read_text() + certificate(program, table) + proof
    if wide:
        source = IMPORTS + correspondence.IMPORTS + source + REFINEMENT + correspondence.certificate(program, table)
    lib.write_text(source)
    run("antt", "check", lib.parent, env=env)
    (dest / "rebuilt.mir").write_text(rebuilt)
    print(f"{path.name} checked {len(table)} functions, {machine.mem[0]} words including header.")
    return Build(program, table, trees, machine, lib, (observed, proof))


def negative(seed, env):
    text = seed.lib.read_text()
    for expr, theorem in [(r"generator = elim .*?heap (\d+)", "booted"),
                          (r"compiler = elim .*?heap (\d+)", "genuine"),
                          (r"returned = \[ (\d+)", "executed")]:
        h = re.search(expr, text)[1]
        word = re.search(rf"A.cell {h} (\d+)", text)[1]
        reject(text, f"A.cell {h} {word}", f"A.cell {h} {int(word) ^ 16}", theorem, env)
    # Change just the recursive target of a dynamic subcall. The decoded
    # bodies must fail the symbolic equation even without the image proofs.
    call = "(function 0 [])"
    small = HEADER + IMPORTS + function_table(seed.program, seed.table) + REFINEMENT
    reject(small, call, "(function 1 [])", "matches", env)
    # Only the upstream rules and independent open equation are in scope.
    # Regenerate each proof for a well-typed mutant. Its register and
    # operand proofs are up to date, but the open equation must fail.
    header = HEADER + IMPORTS + correspondence.IMPORTS
    for i, old, new in [(3, ("constant", ("int", "u64"), "73"), ("constant", ("int", "u64"), "74")),
                        (3, "eq", "ne"),
                        (5, ("constant", ("int", "u64"), "65537"), ("constant", ("int", "u64"), "65536")),
                        (0, ("function", "0", "[]"), ("function", "1", "[]"))]:
        def mutate(t):
            if t == old:
                return new
            if isinstance(t, (list, tuple)):
                return type(t)(map(mutate, t))
            return t

        table = list(seed.table)
        table[i] = mutate(table[i])
        need(table[i] != seed.table[i], "missing MIR mutation site")
        term = correspondence.entry(i, seed.program[i][0], table[i])
        wrong = header + function_table(seed.program, table) + term
        reject_proof(wrong, "run-" + correspondence.NAMES[i], env)
    # Drop the last local. The old symbolic equation still holds because
    # the body is unchanged. Upstream finish_with now fails its type check.
    hits = correspondence.entry(3, seed.program[3][0], seed.table[3])
    checked = header + function_table(seed.program, seed.table) + REFINEMENT + hits
    reject(checked, "make 6 ", "make 5 ", "run-hits", env)
    # Alter the serialized target table alone, leaving all observations intact.
    reject(text, "(constant (int u64) 65535)", "(constant (int u64) 255)", "exact", env)


def boundaries(entry):
    m = Machine(entry)
    # Both malformed primitives must evaluate to arg, even with other inputs.
    for op in ("rebuild", "select"):
        bad = m.pack(("later", op, "arg", "arg"))
        need(m.execute(bad, m.pack("here")) == ARG, "invalid primitive fallback")
    # Quotes are opaque in both folds. Run a tree that explicitly unwraps one.
    q = m.pack(("quote", ("later", "pair", "here", "arg")))
    need(m.execute(q, ARG) == m.cache[("later", "pair", "here", "arg")], "quote mismatch")
    wrap = m.pack(("later", "wrap", "arg", "arg"))
    m.mem[0] = LIMIT - 1
    need(m.execute(wrap, ARG) == LIMIT - 1, "last arena slot failed")
    live = bytes(m.mem)[8 * ARG:]
    try:
        m.execute(wrap, ARG)
    except ValueError as exc:
        need(str(exc) == "evaluator exhausted its arena", "unexpected error")
    else:
        raise ValueError("allocator accepted an overflowing allocation")
    need(m.mem[0] == LIMIT + 1 and bytes(m.mem)[8 * ARG:] == live, "overflow changed a live cell")


def probe(seed, env):
    """Run the symbol-key test over actual Rattle bytes and stack frames."""
    m = Machine(None)
    x = m.pack(("later", ("label", 8), "arg", "arg"))
    cells = handles(m.mem[:m.mem[0]])
    with tempfile.TemporaryDirectory() as work:
        path = project(Path(work), "probe-tree-match")
        lib = json.loads((Path(work) / "antt-project.json").read_text())["name"]
        shutil.copyfile(HERE / "Probe.antt", path.with_name("Probe.antt"))
        # Function 3 is hits. Test both outcomes on a label node with children.
        checks = [f"probe-at 3 {fs} {24 + k * 256} {x} {cells}"
                  for fs in ("input", "output") for k in (8, 9)]
        path.write_text(f"""pub mod Probe
from {lib}.Probe use probe-at
from std.Option use Option
""" + seed.lib.read_text() + f"""
abbrev pub answers : List (Option ℕ)
answers = [ {", ".join(checks)} ]
""")
        result = run("antt", "nf", "--whole", "--process-memory", "2400MiB",
                     path, "answers", env=env).strip()
        need(result == "some 1 ∷ some 0 ∷ some 1 ∷ some 0 ∷ []", f"MIR tag probe failed: {result}")
    print("Rattle byte-level source and residual probes accepted the label and rejected a mismatch.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="also compile this Words program in the rebuilt evaluator")
    parser.add_argument("--replay", action="store_true", help="prove M M M by executing the packed MIR in AnTT")
    args = parser.parse_args()
    examples = {"fibonacci": ([10, 0], 55), "sum": ([4, 0, 7, 2, 3, 8], 20)}
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        seed = certify(DEST, HERE / "mixie.word", env)
        # Re-execute the exact rebuilt table via an independent native backend.
        entry = native(DEST, seed.program, seed.table)
        replay = Machine(entry)
        need(bootstrap(replay, seed.trees) == seed.snapshot_proof
             and bytes(replay.mem) == bytes(seed.machine.mem), "native replay changed the arena")
        print("Rebuilt MIR equals seed. Native replay agrees on every arena cell.")
        boundaries(interpreter(seed.table))
        boundaries(entry)
        sources = {k: HERE / "examples" / (k + ".word") for k in examples}
        if args.source:
            sources["custom"] = args.source
        samples = {}
        for name, path in sources.items():
            dest = DEST / name
            build = certify(dest, path, env, entry)
            samples[name] = backend.native(build.table, build.program)
        names = proof_names(DEST, ["matches", "universal", "series", "linked", "sound",
                                   "projections-upstream", "matching", "tested", "exhaustion", "boundary"])
        if args.replay:
            names.extend(full_replay(seed, env))
        recheck(cache, [DEST] + [DEST / key for key in samples],
                extra=("packed", "booted", "projections", "fixed", "derives", "genuine", "works",
                       "executed", "identical", "validated"),
                step_limit=REPLAY_STEPS if args.replay else None,
                include=(*names, "Mixer.StageArena.checked", "Mixer.Stage.executes",
                         "Mixer.StageArena.fresh", "Mixer.StageArena.preserves",
                         "Mixer.StageArena.shared", "Mixer.StageArena.cycle"))
        print("Checked all six Rattle denotations, form and symbol matches, final slot and two overflow calls.")
        if args.replay:
            print("Both kernels checked M M M from initial bytes through Rattle enter and recursive calls to the generator.")
        for name, source in samples.items():
            dest = DEST / name
            (dest / "compiled.c").write_text(source)
            run(*FLAGS, HERE / "run.c", dest / "compiled.c", "-o", dest / "candidate")
            if name in examples:
                argv, answer = examples[name]
                need(int(run(dest / "candidate", *map(str, argv))) == answer, f"{name} mismatch")
                print(f"{name} returned {answer}.")
            else:
                print(dest / "compiled")
            (dest / "candidate").replace(dest / "compiled")
        probe(seed, env)
        negative(seed, env)
        for name in ("generator", "compiler"):
            result = normal(seed.lib, name, env).replace("Mixer.Words.", "")
            image.term(result)
            (DEST / (name + ".tree")).write_text(result)
    print(DEST / "compiler.tree")


if __name__ == "__main__":
    main()
