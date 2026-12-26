"""A common proof workload on slices of the pinned linked producer image."""
from hashlib import sha256
from pathlib import Path
import sys
from subprocess import TimeoutExpired

import laws
sys.path.insert(0, str(laws.MINI / "modules"))
from persistent import Definition, build
from store import Store

IMAGE = laws.INSTR.parent / "pinned/s.bin"
DECODER = laws.MINI / "proofs/value-le.scm"
# Header, record boundaries, payload, a truncated last word, and EOF.
OFFSETS = (0, 32, 48, 96, 512, 4096, 54061, 54072)


def slicing(kind):
    """Build a curried List Nat -> Nat -> List Nat by structural elimination.

    The delayed result of rec avoids eagerly evaluating shorter prefixes
    for every value of k. Both operations return [] on empty input.
    """
    base, step = {
        "take": ("(empty Nat)", "(cons b (app rest i))"),
        "drop": ("(cons b (app rest 0))", "(app rest i)"),
    }[kind]
    return f"""(lam items (List Nat)
      (fold (lam k Nat (empty Nat))
        (lam b Nat (lam rest (pi k Nat (List Nat))
          (lam k Nat
            (app (rec (lam j Nat (pi ignored Nat (List Nat)))
                   (lam ignored Nat {base})
                   (lam i Nat (lam old (pi ignored Nat (List Nat))
                     (lam ignored Nat {step}))) k) 0)))) items))"""


def byte_source(phase):
    """Two cumulative, definitionally equal edits to an isolated source copy."""
    data = (laws.INSTR / "Bytes.antt").read_text()
    if phase in ("decode-edit", "size-edit"):
        for name in (["value-le"] if phase == "decode-edit" else ["value-le", "length"]):
            anchor = f"{name} [] = 0\n"
            if data.count(anchor) != 1:
                raise ValueError(f"unexpected {name} declaration")
            data = data.replace(anchor, f"{name} [] = 0 + 0\n")
    return data


def definitions(data):
    def provenance(module):
        return sha256((laws.INSTR / f"{module}.antt").read_bytes()).hexdigest()

    # Each lane fixes its offset. The bytes are still dynamic. Both real
    # scalar clients and the list client share these two linked functions.
    def origin(name):
        # These two functions are self-recursive and import only stock
        # primitives. Bind the declaration and its common imports.
        imports = [line for line in data.splitlines() if line.startswith("from ")]
        header = f"abbrev pub {name} :"
        if data.count(header) != 1:
            raise ValueError(f"missing or duplicate declaration {name}")
        body = data[data.index(header):].split("\n\n", 1)[0]
        return sha256("\n".join(imports + [body]).encode()).hexdigest()

    modules = [Definition("decode", DECODER.read_text(), domain="list",
                          provenance=origin("value-le"))]
    for i in range(2):
        section = f"(app (app {slicing('drop')} xs) {8*i})"
        term = f"(lam xs (List Nat) (app decode (app (app {slicing('take')} {section}) 8)))"
        modules.append(Definition(f"lane-{i}", term, ("decode",), "list", provenance("Checksum")))
    # An independent reader supplies a size observation and an edit control.
    modules.append(Definition("size", "(lam xs (List Nat) (fold 0 (lam b Nat (lam n Nat (suc n))) xs))",
                              domain="list", provenance=origin("length")))
    return modules


def windows():
    data = IMAGE.read_bytes()
    if len(data) != 54072:
        raise ValueError("unexpected producer image length")
    return [list(data[offset:offset + 16]) for offset in OFFSETS]


def queries(samples):
    return [(name, xs) for xs in samples for name in ("lane-0", "lane-1", "size")]


def expected(samples):
    return [v for xs in samples for v in (int.from_bytes(bytes(xs[:8]), "little"),
                                           int.from_bytes(bytes(xs[8:16]), "little"), len(xs))]


def literal(values):
    return "(" + " ∷ ".join([*map(str, values), "[]"]) + ")"


def render(lib, samples, values, staged, *, wrong=False):
    """The theorem statements are identical for the two proof strategies."""
    names = []
    for module, op, law in (("Chunk", "word-at", "decoded-word-at"),
                            ("Header", "word", "decoded-word"),
                            ("Pair", "words", "decoded-words"),
                            ("Size", "length", None)):
        origin = {"Chunk": "Checksum", "Header": "Image", "Pair": "Image", "Size": "Bytes"}[module]
        lines = [f"from InstrTable.{origin} use {op}", "from Prim.Native.Nat use ℕ",
                 "from std.List use List, [], ◌∷◌", "from std.Path use refl, ◌≡◌"]
        if staged and law:
            lines += [f"from Clients.Word use {law}", "from std.Path use sym"]
        for j, xs in enumerate(samples):
            first, second, size = values[3*j:3*j+3]
            if wrong and module == "Chunk" and j == 0:
                first += 1
            arg = f"input-{j}"
            lines += [f"abbrev {arg} : List ℕ", f"{arg} = {literal(xs)}"]
            if module == "Pair":
                observations = [(2, literal([first, second]))]
            elif module == "Size":
                observations = [(None, size)]
            else:
                observations = [(0, first), (1, second)]
            for index, value in observations:
                name = f"sample-{j}" + ("" if index is None else f"-{index}")
                args = arg if index is None else f"{index} {arg}"
                proof = f"sym ({law} {args})" if staged and law else "refl"
                lines += [f"pub {name} : {op} {args} ≡ {value}", f"{name} = {proof}"]
                names.append(f"Clients.{module}.{name}")
        lib.with_name(module + ".antt").write_text("\n".join(lines) + "\n")
        with lib.open("a") as out:
            out.write(f"pub mod {module}\n")
    return names


def prepare_work(work: Path, mode: str, store_dir: Path, *, wrong=False, phase="cold"):
    """Return all audited claim names, module report and common answer vector."""
    if mode not in ("stock", "staged", "auto"):
        raise ValueError(mode)
    if phase not in ("cold", "warm", "decode-edit", "size-edit"):
        raise ValueError(phase)
    staged = mode != "stock"
    samples = windows()
    data = byte_source(phase)
    oracle = expected(samples)
    report = {}
    if staged:
        try:
            answers, report = build(definitions(data), queries(samples), Store(store_dir))
            if oracle != answers:
                raise ValueError("Mini-AnTT byte readers disagree with the independent oracle")
        except (RuntimeError, ValueError, OSError, TimeoutExpired) as exc:
            if mode != "auto":
                raise
            # Only a failed candidate preparation may fall back. The stock
            # checker and proof replay run outside this handler.
            report = {"fallback": str(exc)}
            staged = False
            answers = oracle
    else:
        answers = oracle
    lib = laws.prepare(work, staged=staged,
                       edited_bytes=data if phase.endswith("-edit") else None)
    clients = render(lib, samples, answers, staged, wrong=wrong)
    return (laws.CLAIMS if staged else []) + clients, report, answers
