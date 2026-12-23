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
        marker = "native-0-packet = [ 2,"
        if text.count(marker) != 1:
            raise ValueError("packet literal missing")
        module.write_text(text.replace(marker, "native-0-packet = [ 3,"))
        bad = subprocess.run(["antt", "check", "--no-cache", root], text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if bad.returncode != 1 or "native-0-certificate" not in bad.stdout or "TypeMismatch" not in bad.stdout:
            raise ValueError(bad.stdout[:2000])
        print("PASS altered packet rejected at the certificate")

    # New request outside the two frozen interpreter families.
    image = Program(("word",), 1, 3, (
        ("static", 1, 0), ("branch", 1, 2, 5), ("add", 2, 0, 1),
        ("emit", 2), ("return", 2), ("refuse",),
    )).to_words()
    specialize(image, [17])
    for invalid, args in [(image, []), (Program((), 0, 0, (("jump", 0),)).to_words(), [])]:
        try:
            specialize(invalid, args)
        except ValueError:
            continue
        raise AssertionError("accepted unsupported input")
    print("PASS fresh checked specialization, wrong arity and cycle rejected")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
