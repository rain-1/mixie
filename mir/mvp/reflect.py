"""Rebuild the inspector and the six-function evaluator from returned words."""
import os
import tempfile

import backend
import bootstrap
import correspondence
from compile import HEADER, HERE, MIR, certificate, project, recheck, run
from frontend import encode, need, parse
from stage import reject

DEST = MIR.parent / "out/reflect"
HALF = 32768
LIMIT = 150_000_000
COMMON = HEADER + """use Mixer.Reflect as A
use Mixer.ReflectSelf as Self
use Mixer.ReflectCodec as Codec
use Mixer.ReflectCheck as Check
use Mixer.ReflectMemory as Memory
from Mixer.ReflectChecks use variants
from Mixer.StageMachine use low
from Prim.Native.Nat use ℕ
from std.Option use none
"""
IMPORTS = COMMON + "from std.Option use some\n"

# The expected source appears only in checks. Recompilation takes both
# local counts and instructions from the decoder of the returned image.
BUILD = """
abbrev program : Pipeline.Module
program = elim (Check.decode returned) [ some ps ↦ ps | none ↦ [] ]

pub origin : Check.decode returned ≡ some expected
origin = refl

pub actual : some returned ≡ Memory.read (A.size expected) visit.out (low (A.answer expected))
actual = sym visit.image

abbrev input : List Function
input = Pipeline.original program

abbrev pub bodies : List Body
bodies = map (λ f. (version blank f).body) input

abbrev pub slots : List ℕ
slots = map (λ f. f.0) program
"""


def module(text):
    return "[\n  " + ",\n  ".join(
        f"({n}, {encode(bootstrap.arena(code))})" for n, code in parse(text)) + "\n]"


def normal(lib, name, env):
    return run("antt", "nf", "--whole", "--step-limit", str(LIMIT), lib, name, env=env)


def check(lib, env):
    run("antt", "check", "--step-limit", str(LIMIT), lib.parent, env=env)


def prepare(directory, source, env):
    directory.mkdir(parents=True, exist_ok=True)
    lib = project(directory, source)
    lib.write_text(source)
    check(lib, env)
    return lib


REBUILT = """
-- Relate the exact table to the second inspector run, then use the
-- existing evaluator proofs on this specific, rebuilt function table.
abbrev recovered : List Function
recovered = A.rebuild (A.size expected) visit.out (A.answer expected)

pub installed : recovered ≡ output
installed = visit.executable ∙ exact

pub rebuilt-sound : Up.Sound recovered
rebuilt-sound = rw installed sound

pub rebuilt-projections : Series.Projections recovered
rebuilt-projections = rw installed projections-upstream
"""


def build(name, source, env, *, evaluator=False):
    folder = DEST / name
    lib = prepare(folder, source + BUILD, env)
    table = backend.decode(normal(lib, "bodies", env))
    slots = backend.decode(normal(lib, "slots", env))
    layout = [(int(n), None) for n in slots]
    need(len(layout) == len(table) > 0, "missing or mismatched decoded functions")
    proofs = certificate(layout, table)
    if evaluator:
        proofs += bootstrap.REFINEMENT + correspondence.certificate(layout, table) + REBUILT
    lib.write_text(lib.read_text() + proofs)
    check(lib, env)
    return bootstrap.native(folder, layout, table)


def returned(words):
    return "abbrev returned : Codec.Stream\nreturned = [ " + ", ".join(map(str, words)) + " ]\n"


def inspect(fn, words, count):
    need(0 < len(words) <= HALF, "bad fixture size")
    mem = (bootstrap.Word * (2 * HALF))()
    mem[:len(words)] = words
    # Poison the output so untouched zero fields cannot pass by accident.
    mem[HALF:] = [0xA55A] * HALF
    before = list(mem)
    result = fn(mem, 0, len(words))
    root = result & 65535
    need(root == HALF and result >> 16 == count, "incorrect root or branch count")
    end = root + len(words)
    need(mem[:root] == before[:root] and mem[end:] == before[end:], "out-of-region store")
    image = mem[root:end]
    need(image == words, "changed representation")
    return image


def edge_tests(fn, images, counts, env):
    # The four valid modules differ by one live literal, local or target.
    copies = [inspect(fn, xs, n) for xs, n in zip(images, counts, strict=True)]
    need(counts == [1] * 4 and len(set(map(tuple, copies))) == 4, "lost a live operand")
    streams = ", ".join("[ " + ", ".join(map(str, xs)) + " ]" for xs in copies)
    prepare(DEST / "changes", IMPORTS + f"""
pub changed : map Check.decode [ {streams} ] ≡ map some variants
changed = refl
""", env)
    # Capacity checks apply even to raw streams before syntax validation.
    inspect(fn, [1] * HALF, HALF)
    mem = (bootstrap.Word * (2 * HALF))(*([0xA55A] * (2 * HALF)))
    before = list(mem)
    for length, expected in ((0, HALF), (HALF + 1, 0), (2**64 - 1, 0)):
        need(fn(mem, 0, length) == expected and list(mem) == before, "bad length guard")


def evaluator_test(fn):
    mem = (bootstrap.Word * 65536)()
    # Same arena as native/packed/Whole.antt.
    mem[:13] = [13, 11, 0, 0, 0, 0, 0, 0, 0, 2, 3,
                9 + (9 << 32) + (10 << 48), 2312 + (11 << 32) + (8 << 48)]
    root = fn(mem, 12, 11)
    need(root == 15 and mem[0] == 16 and mem[root] == 9 + (11 << 32) + (11 << 48),
         "rebuilt evaluator did not construct the final pair")


def main():
    report = DEST / "report.txt"
    report.unlink(missing_ok=True)
    walker = module((HERE / "reflect.word").read_text())
    evaluator = module((HERE / "mixie.word").read_text())
    source = IMPORTS + f"""
abbrev walker : Pipeline.Module
walker = {walker}

pub same-source : walker ≡ Self.program
same-source = refl

abbrev evaluator : Pipeline.Module
evaluator = {evaluator}

abbrev pub images : List Codec.Stream
images = map Codec.encode (walker ∷ evaluator ∷ variants)

abbrev pub counts : List ℕ
counts = map Codec.branches (walker ∷ evaluator ∷ variants)
"""
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        lib = prepare(DEST / "inputs", source, env)
        images = [list(map(int, xs)) for xs in backend.decode(normal(lib, "images", env))]
        counts = list(map(int, backend.decode(normal(lib, "counts", env))))
        own = IMPORTS + """
abbrev expected : Pipeline.Module
expected = Self.program

pub visit : A.Copy (Pipeline.compiled Self.program) expected (A.initial expected)
visit = Self.self
"""
        first = build("first", own + "abbrev returned : Codec.Stream\nreturned = Codec.encode Self.program\n", env)
        new = inspect(first, images[0], counts[0])
        copy = build("second", own + returned(new), env)
        need(inspect(copy, new, counts[0]) == new, "second generation changed the copier")
        edge_tests(copy, images[2:], counts[2:], env)
        result = inspect(copy, images[1], counts[1])
        client = bootstrap.IMPORTS + correspondence.IMPORTS + COMMON + f"""
abbrev expected : Pipeline.Module
expected = {evaluator}

pub visit : A.Copy (A.rebuild (A.size Self.program) Self.self.out (A.answer Self.program))
    expected (A.initial expected)
visit = Self.second expected (refl, refl, omega)
"""
        machine = build("evaluator", client + returned(result), env, evaluator=True)
        evaluator_test(machine)
        evaluator_theorems = bootstrap.proof_names(
            DEST / "evaluator", ["linked", "installed", "rebuilt-sound", "rebuilt-projections"])
        recheck(cache, [DEST / n for n in ("first", "second", "evaluator")],
                extra=("origin", "actual", "visit"),
                include=(*evaluator_theorems, "Mixer.ReflectCodec.roundtrip", "Mixer.ReflectCodec.structural",
                         "Mixer.ReflectCheck.complete", "Mixer.ReflectCheck.sound",
                         "Mixer.ReflectRun.reject", "Mixer.ReflectRun.tally",
                         "Mixer.ReflectFlow.ready", "Mixer.ReflectFlow.invariant",
                         "Mixer.ReflectChecks.noncanonical", "Mixer.Reflect.from-bytes",
                         "Mixer.Reflect.correct", "Mixer.Reflect.admitted",
                         "Mixer.ReflectSelf.compiled-correct", "Mixer.ReflectSelf.linked",
                         "Mixer.ReflectSelf.universal", "Mixer.ReflectSelf.self", "Mixer.ReflectSelf.second"),
                step_limit=LIMIT)
        # Rejected proofs leave incomplete modules in the disposable cache.
        reject((MIR / "src/ReflectSelf.antt").read_text(),
               "op 9 1 (copy 6) (copy 5) 1", "op 9 1 (copy 6) (copy 5) 0", "linked", env)
        reject(own + returned(new) + BUILD, "visit.out (low (A.answer expected))",
               "visit.out 1", "actual", env)
        text = (f"Inspector: {len(images[0])} words, {counts[0]} branches, copy at {HALF}\n"
                f"Evaluator: {len(images[1])} words, {counts[1]} branches, 6 functions\n"
                "Passed live literal, register, callee and arena boundary tests.\n"
                "Rebuilt inspector reproduced itself and rebuilt the evaluator.\n"
                "Rechecked evaluator soundness and projection laws on the returned table.\n"
                "Rebuilt evaluator returned pair(11, 11) at 15.\n")
        report.write_text(text)
        print(text, end="")


if __name__ == "__main__":
    main()
