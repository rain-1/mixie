#!/usr/bin/env python3
"""Replay independent boundary checks for the fixed Mixie optimizer."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[4]
NEXT = ROOT / "mir/sol/next"
PROJECT = ROOT / "out/analyzer-native"


def run(script, *args):
    subprocess.run([sys.executable, "-B", script, *args], cwd=ROOT, check=True)


def rejects(operation, diagnostic):
    try:
        operation()
    except ValueError as error:
        if diagnostic not in str(error):
            raise
    else:
        raise RuntimeError(f"Expected rejection containing {diagnostic!r}")


def check_image(work, host):
    verifier = runpy.run_path(str(NEXT.parent / "native-optimizer/verify-image.py"))
    expected = verifier["checked_image"](PROJECT)
    verifier["compare"](PROJECT / "mixie", expected)
    mutant = work / "mutant"
    offset = len(expected) // 2
    changed = bytearray(expected)
    changed[offset] ^= 1
    mutant.write_bytes(changed)
    rejects(lambda: verifier["compare"](mutant, expected), f"file offset {offset:#x}")
    mutant.write_bytes(expected[:-1])
    rejects(lambda: verifier["compare"](mutant, expected), f"expected {len(expected)}")
    print(f"Checked {len(expected)} bytes, SHA-256 {hashlib.sha256(expected).hexdigest()}.",
          flush=True)
    if host:
        checked = work / "mixie"
        checked.write_bytes(expected)
        checked.chmod(0o700)
        result = subprocess.run(["./mixie"], cwd=work, env={"LC_ALL": "C"},
                                capture_output=True, timeout=30)
        if result.returncode or result.stdout or result.stderr:
            raise RuntimeError(f"Expected a silent host exit zero, got {result}")
        print("Exact checked bytes exited zero on this host with empty stdout and stderr.",
              flush=True)


def check_manifest(work):
    # Minimal structurally valid fixture for verify(), with inert file contents.
    certificate = runpy.run_path(str(NEXT / "certificate/check.py"))
    verify = certificate["verify"]
    manifest = work / certificate["MANIFEST"]
    elf = work / certificate["ELF"]

    def seal():
        manifest.write_text(json.dumps({
            "format": certificate["FORMAT"],
            "files": certificate["inventory"](work),
        }), encoding="utf-8")
        return hashlib.sha256(manifest.read_bytes()).hexdigest()

    work.mkdir()
    for path in (elf, work / certificate["BUILD"] / "src/Checked.antt",
                 work / certificate["LOADED"] / "src/Final.antt"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture")
    trusted = seal()
    verify(work, trusted)
    elf.write_bytes(b"changed")
    rejects(lambda: verify(work), "file size or SHA-256 mismatch: mixie")
    seal()
    verify(work)
    rejects(lambda: verify(work, trusted), "manifest SHA-256 mismatch")
    print("Manifest integrity accepted a resealed mutation and the original pin rejected it.",
          flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, help="optionally run the launch matrix with x86-run")
    parser.add_argument("--host", action="store_true", help="run the checked ELF on this Linux host")
    parser.add_argument("--proofs", action="store_true", help="replay the MIR overflow proof")
    parser.add_argument("--clients", action="store_true", help="check the independent client fixtures")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="mixie-boundary-") as directory:
        work = Path(directory)
        check_manifest(work / "bundle")
        check_image(work, args.host)
    run(NEXT / "stack/check.py")
    run(NEXT / "output/check.py")
    if args.clients:
        run(NEXT / "inputs/check.py")
    if args.proofs:
        run(NEXT / "termination/check.py", "--kernels")
    if args.model is not None:
        run(NEXT / "launch.py", args.model.resolve(strict=True))


if __name__ == "__main__":
    main()
