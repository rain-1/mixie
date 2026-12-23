"""Audit fresh Rattle outputs and test the packet-level certificate boundary."""
from pathlib import Path
import subprocess
import sys
import tempfile

from specialize import Program, SpecializationRequest, prove, specialize
from freeze_store import Store


def check(directory):
    if not (directory / "manifest.json").is_file():
        raise ValueError("unsealed directory")
    get = Store(directory).get
    cases = []
    for family in ("acc", "stack"):
        source = Program.from_words(get(family))
        for index in range(3):
            prefix = f"{family}_{index}_"
            args = get(prefix + "program")
            request = SpecializationRequest(source, tuple(enumerate(args)), 1000000, 1)
            packet = get(prefix + "first")
            if packet != get(prefix + "second") or packet != get(prefix + "third"):
                raise ValueError(f"{prefix} unequal returned packets")
            cases.append((request, packet))

    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        prove(root, cases)
        # Bypass the Python decoder after generation. A different packet
        # literal must fail even with the same source, target and tree.
        module = root / "src/Lib.antt"
        text = module.read_text()
        row, = (line for line in text.splitlines() if line.startswith("native-0-target = "))
        head, sep, tail = row.partition("jump ")
        if not sep:
            raise ValueError("missing folded branch")
        wrong_jump = head + sep + "0," + tail.split(",", 1)[1]
        overflow = "true ↦ k (pc + 1) (put r x (r y + r z)) n buf\n          | false ↦ failed arena 4 ]"
        for marker, changed, expected in (
                ("native-0-packet = [ 2,", "native-0-packet = [ 3,", "native-0-certificate"),
                (overflow, overflow.replace("arena 4", "arena 3"), "step-refinement"),
                (row, wrong_jump, "native-0-flow")):
            if text.count(marker) != 1:
                raise ValueError(f"mutation site missing for {expected}")
            module.write_text(text.replace(marker, changed))
            bad = subprocess.run(["antt", "check", "--no-cache", root], text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if bad.returncode != 1 or expected not in bad.stdout or "TypeMismatch" not in bad.stdout:
                raise ValueError(bad.stdout[:2000])
            print(f"PASS mutation rejected at {expected}")

    # New request outside the two frozen interpreter families.
    image = Program(("word",), 1, 3, (
        ("static", 1, 0), ("branch", 1, 2, 5), ("add", 2, 0, 1),
        ("emit", 2), ("return", 2), ("refuse",),
    )).to_words()
    specialize(image, [17])
    # A branch folded *after* checked addition needs the actual successful
    # sum in the continuation. An arbitrary result would lose that fact.
    after_add = Program(("word",), 1, 3, (
        ("static", 1, 0), ("add", 2, 1, 1), ("branch", 2, 3, 4),
        ("return", 0), ("refuse",),
    ))
    from runner import decode
    result = specialize(after_add.to_words(), [17])
    if decode(result).variants[0].program.code[2] != ("jump", 3):
        raise AssertionError("known addition did not specialize dispatch")
    for invalid, args in [(image, []), (Program((), 0, 0, (("jump", 0),)).to_words(), [])]:
        try:
            specialize(invalid, args)
        except ValueError:
            continue
        raise AssertionError("accepted unsupported input")
    print("PASS fresh checked specialization, wrong arity and cycle rejected")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
