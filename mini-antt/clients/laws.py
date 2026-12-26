"""Replay the Mini-AnTT decoder clients against the original word readers."""
import json
import os
from pathlib import Path
import runpy
import tempfile

MINI = Path(__file__).resolve().parents[1]
ROOT = MINI.parent
OUT = ROOT / "out" / "mini-antt"
INSTR = ROOT / "mir" / "sol" / "bootstrap" / "instrtable" / "src"
STDLIB = Path(os.environ.get("MINI_ANTT_ROOT", ROOT.parent / "rattle" / "antt")) / "lib"
CLAIMS = [
    "Clients.Decoder.decoded-agrees",
    "Clients.Word.decoded-word-at",
    "Clients.Word.decoded-word",
    "Clients.Word.decoded-words",
]
PROOF = runpy.run_path(str(MINI / "proofs" / "check.py"))
command = PROOF["command"]


def project(work: Path, name: str, **mounts: Path) -> None:
    mounts.update(std=STDLIB, native=STDLIB / "native")
    (work / "antt-project.json").write_text(json.dumps({
        "name": name,
        "mounts": {key: os.path.relpath(target, work) for key, target in mounts.items()},
        "native-extensions": ["nat"],
    }))


def prepare(work: Path, *, staged=True, edited_bytes=None) -> Path:
    """Prepare a fresh project. Add client modules to the returned Lib.antt."""
    work = work.resolve()
    instr = work / "instrtable"
    (instr / "src").mkdir(parents=True)
    # Point each transitive dependency at its stock source. Only the module
    # manifest and mount paths are local to this scratch project.
    modules = ("Bytes", "Checksum", "Schema", "Wire", "Unit", "Lower", "Link", "Types", "Image")
    for module in modules:
        dest = instr / "src" / f"{module}.antt"
        if module == "Bytes" and edited_bytes is not None:
            dest.write_text(edited_bytes)
        else:
            dest.symlink_to(INSTR / f"{module}.antt")
    (instr / "src" / "Lib.antt").write_text("".join(f"pub mod {module}\n" for module in modules))
    project(instr, "InstrTable")
    project(work, "Clients", InstrTable=instr)

    source = work / "src"
    source.mkdir()
    if not staged:
        lib = source / "Lib.antt"
        lib.write_text("")
        return lib
    (source / "Decoder.antt").write_text(
        PROOF["IMPORTS"] + (MINI / "ListLaws.antt").read_text()
        + (OUT / "value-le.antt").read_text() + PROOF["DECODE_LAW"]
        + "\nabbrev pub mini-decode : List ℕ → ℕ\nmini-decode = decoded\n"
    )
    (source / "Word.antt").write_text((MINI / "clients" / "Word.antt").read_text())
    lib = source / "Lib.antt"
    lib.write_text("pub mod Decoder\npub mod Word\n")
    return lib


def audit(cache: Path, claims: list[str]) -> str:
    show = [flag for claim in claims for flag in ("--show", claim)]
    output = command(cache, "antt-core", "--kernel", "both", "--allow-native-ext",
                     "nat", "-j", "1", *show, cache).stdout
    lines = output.splitlines()
    audited = [lines[i - 1].split('"')[1] for i, line in enumerate(lines)
               if line.startswith("-- it rests on ") and line.endswith("; axioms: none")]
    if not (output.rstrip().endswith("passed") and "kernel: new" in output
            and "kernel: proved" in output and sorted(audited) == sorted(claims)):
        raise ValueError(f"incomplete audit, got {audited}")
    return output


def check(work: Path) -> None:
    source = prepare(work)
    cache = work / "cache"
    command(cache, "antt", "check", "-j", "1", source.parent)
    (OUT / "client-laws-audit.txt").write_text(audit(cache, CLAIMS))
    print("PASS generic Checksum.word-at, Image.word and Image.words clients with both AnTT kernels, no axioms")

    word = source.with_name("Word.antt")
    original = word.read_text()
    control = """
wrong-index : (xs : List ℕ) →
    mini-decode (take-front 8 (drop-front 8 xs)) ≡ word 0 xs
wrong-index xs = decoded-word 1 xs
"""
    try:
        word.write_text(original + control)
        rejected = command(work / "control-cache", "antt", "check", "--no-cache", "-j", "1", word, status=1)
    finally:
        word.write_text(original)
    diagnostic = rejected.stderr + rejected.stdout
    if "TypeMismatch: in `wrong-index`" not in diagnostic:
        raise ValueError(f"wrong-index failed unexpectedly\n{diagnostic}")
    print("PASS wrong-index rejected with a path endpoint mismatch")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        check(Path(directory))
