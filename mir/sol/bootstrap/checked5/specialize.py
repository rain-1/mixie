"""Only release a fresh native Rattle specialization after two kernel checks."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path[:0] = [str(BASE), str(BASE / "futamura"), str(BASE / "validate5")]
from law5.check import setup, CORE, PROJECT
from backend import native, checked_input
from reference import Program, SpecializationRequest
from runner import decode
from translation import verify

OPS = dict(const="constant", static="static", add="add", eq="equal", load="load",
           emit="write", jump="jump", branch="split", **{"return": "return-word", "refuse": "stop"})


def code(program):
    rows = []
    for pc, (op, *args) in enumerate(program.code):
        if op not in OPS or (op == "jump" and args[0] <= pc) or (op == "branch" and min(args[1:]) <= pc):
            raise ValueError(f"unsupported instruction or backward edge at {pc}")
        rows.append(" ".join([OPS[op], *map(str, args)]))
    return "[ " + ", ".join(rows) + " ]"


def literal(xs):
    return "[ " + ", ".join(map(str, xs)) + " ]" if xs else "[]"


def flow(program):
    """Supply the shape of the proof. Only the kernel resolves a branch."""
    remaining = 32768

    def walk(pc):
        nonlocal remaining
        remaining -= 1
        if remaining < 0:
            raise ValueError("symbolic path budget exhausted")
        op, *args = program.code[pc]
        if op in ("return", "refuse"):
            child = "refl"
        elif op == "branch":
            child = f"({walk(args[1])}, {walk(args[2])})"
        elif op == "jump":
            child = walk(args[0])
        elif op == "load":
            child = f"λ v{pc}. {walk(pc + 1)}"
        else:
            child = walk(pc + 1)
        return f"(refl, refl, refl, {child})"

    return walk(0)


def claim(name, req, words):
    verify(req.program.to_words(), [v for _, v in req.bindings], words)
    linked = decode(words)
    if linked.request != req or len(linked.variants) != 1 or linked.static:
        raise ValueError("unexpected specialization")
    source = req.program
    args = [v for _, v in req.bindings]
    params = f"{name}-req {name}-packet {name}-source {name}-args {name}-target {source.inputs} {source.registers}"
    return f"""
abbrev {name}-req : List ℕ
{name}-req = {literal(req.to_words())}
abbrev {name}-packet : List ℕ
{name}-packet = {literal(words)}
abbrev {name}-source : List Op
{name}-source = {code(source)}
abbrev {name}-target : List Op
{name}-target = {code(linked.variants[0].program)}
abbrev {name}-args : List ℕ
{name}-args = {literal(args)}

pub {name}-forward : (forward {name}-source ≡ true) × (forward {name}-target ≡ true)
{name}-forward = (refl, refl)

pub {name}-flow : (xs : Memory) →
    Flow {name}-source {name}-target {name}-args (length {name}-source) 0
         (λ i. elim (ltb i {source.inputs}) [ true ↦ xs i | false ↦ 0 ])
{name}-flow xs = {flow(linked.variants[0].program)}

pub {name}-certificate : Certified {params}
{name}-certificate = (refl, refl, {name}-forward, refl, refl, {name}-flow)

pub {name}-law : (xs arena : Memory) (rd len wr cap : ℕ) (fuel : std.Nat.ℕ) →
    observe fuel (tree {name}-target {name}-args {source.inputs} xs) arena rd len wr cap 0 empty ≡
    observe fuel (tree {name}-source {name}-args {source.inputs} xs) arena rd len wr cap 0 empty
{name}-law = specialization-law {params} {name}-certificate

pub {name}-direct : (xs arena : Memory) (rd len wr cap : ℕ) (fuel : std.Nat.ℕ) →
    direct {name}-target {name}-args {source.inputs} xs arena rd len wr cap fuel ≡
    direct {name}-source {name}-args {source.inputs} xs arena rd len wr cap fuel
{name}-direct = direct-law {params} {name}-certificate

pub {name}-checked : (xs mem : List ℕ) (rd len wr cap : ℕ) (fuel : std.Nat.ℕ) →
    checked {name}-target {name}-args {source.inputs} xs mem rd len wr cap fuel ≡
    checked {name}-source {name}-args {source.inputs} xs mem rd len wr cap fuel
{name}-checked = entry-law {params} {name}-certificate
"""


IMPORTS = """from std.Bool use Bool, ◌&&◌, ◌||◌
from native.Bool use leb, ltb-eq-true_iff
from native.List use length, get_or, get_or_irrel
from std.List use List, [], ◌∷◌, ◌++◌
from std.Path use ap, sym, ◌∙◌
"""


def definitions():
    return [(HERE / p).read_text() for p in ("Packet.antt", "Flow.antt", "Direct.antt", "Entry.antt")]


def prove(directory, cases):
    parts = definitions()
    audit = ["specialization-law", "direct-law", "step-refinement", "evaluator-refinement", "flow-sound", "derive-trees",
             "valid-lookup", "entry-law", "invalid-entry"]
    for index, (req, words) in enumerate(cases):
        name = f"native-{index}"
        parts.append(claim(name, req, words))
        audit.extend([name+"-certificate", name+"-law", name+"-forward", name+"-direct", name+"-flow", name+"-checked"])
    source, cache, env = setup(directory, parts)
    source.write_text(IMPORTS + source.read_text())
    subprocess.run(["antt", "check", source.parent], env=env, check=True)
    flags = [v for item in audit for v in ("--show", PROJECT+"."+item)]
    report = subprocess.run([*CORE, "both", *flags, cache], text=True, stdout=subprocess.PIPE, check=True)
    lines = [line for line in report.stdout.splitlines() if line.startswith("-- it rests on ")]
    if len(lines) != len(audit) or not all(line.endswith("; axioms: none") for line in lines):
        raise ValueError("missing or nonempty kernel audit")
    print(f"PASS {len(audit)} claims including packet and observation proofs, both kernels, zero axioms")


def specialize(image, args):
    image, args = list(image), tuple(args)
    if not image or image[0] != 1:
        raise ValueError("expected B1 image")
    checked_input(image)
    source = Program.from_words(image)
    code(source)
    if len(args) != len(source.static):
        raise ValueError("arity mismatch")
    req = SpecializationRequest(source, tuple(enumerate(args)), 1000000, 1)
    words = tuple(native(source.to_words(), list(args)))
    with tempfile.TemporaryDirectory() as work:
        prove(Path(work), [(req, words)])
    return words


def main():
    import argparse
    from backend import pack, unpack

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="B1 interpreter image (little-endian u64)")
    parser.add_argument("program", type=Path, help="static words (little-endian u64)")
    parser.add_argument("output", type=Path, help="new file for the certified linked packet")
    args = parser.parse_args()
    words = specialize(unpack(args.image.read_bytes()), unpack(args.program.read_bytes()))
    # Check before publishing, and never replace an existing artifact.
    with tempfile.NamedTemporaryFile(dir=args.output.parent) as staged:
        staged.write(pack(words))
        staged.flush()
        args.output.hardlink_to(staged.name)


if __name__ == "__main__":
    main()
