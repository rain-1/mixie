#!/usr/bin/env python3
"""Replay the rebuilt analyzer and check its binary residual witness."""
import argparse
import ctypes
from pathlib import Path
import struct
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[4]
PROJECT = ROOT / "out/analyzer-native"
ANALYZER = ROOT / "out/stack/analyzer/mixie.so"
ARENA_WORDS = 65536
CURSOR = 65488
WIRE = struct.Struct("<48Q")


def normal(module, name):
    return subprocess.check_output(
        ["antt", "nf", "--whole", "--step-limit", "400000000000",
         f"src/{module}.antt", name],
        cwd=PROJECT, encoding="utf-8", timeout=120,
    ).strip()


def words(module, name):
    fields = normal(module, name).split(" ∷ ")
    if fields[-1] != "[]":
        raise ValueError(f"{module}.{name} did not normalize to a word list")
    return [int(field) for field in fields[:-1]]


def replay():
    if sys.byteorder != "little":
        raise ValueError("the analyzer replay requires a little-endian host")
    word = ctypes.c_uint64
    optimize = ctypes.CDLL(str(ANALYZER)).compiled
    optimize.argtypes = [ctypes.POINTER(word), word, word]
    optimize.restype = word
    arena = (word * ARENA_WORDS)()

    self_image = words("Analyzer", "returned")
    arena[1:1 + len(self_image)] = self_image
    first = optimize(arena, len(self_image), int(normal("Analyzer", "budget")))
    if first != ARENA_WORDS - len(self_image) or arena[first:] != self_image:
        raise ValueError("the rebuilt analyzer failed its self-image check")

    supplied = words("Client", "supplied")
    if len(supplied) != 58:
        raise ValueError(f"expected 58 client input words, got {len(supplied)}")
    arena[1:1 + len(supplied)] = supplied
    cursor = optimize(arena, len(supplied), int(normal("Client", "budget")))
    if cursor != CURSOR:
        raise ValueError(f"client cursor is {cursor}, expected {CURSOR}")
    address = ctypes.addressof(arena) + cursor * ctypes.sizeof(word)
    return ctypes.string_at(address, WIRE.size)


def compare(actual, expected):
    if len(actual) != len(expected):
        raise ValueError(f"expected {len(expected)} bytes, got {len(actual)}")
    for offset, (have, want) in enumerate(zip(actual, expected)):
        if have != want:
            raise ValueError(
                f"byte {offset} (word {offset // 8}, lane {offset % 8}): "
                f"expected {want:#04x}, got {have:#04x}"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--emit", action="store_true", help="write raw witness to stdout")
    mode.add_argument("--check", type=Path, help="compare a captured payload with the witness")
    args = parser.parse_args()
    try:
        residual = words("Client", "returned")
        if len(residual) != 48:
            raise ValueError(f"expected 48 residual words, got {len(residual)}")
        expected = WIRE.pack(*residual)
        actual = replay()
        compare(actual, expected)

        corrupted = bytearray(actual)
        corrupted[15] ^= 1
        try:
            compare(corrupted, expected)
        except ValueError as error:
            if not str(error).startswith("byte 15 "):
                raise
            print(f"Negative test rejected mutation at {error}", file=sys.stderr)
        else:
            raise ValueError("negative test accepted a one-bit mutation")

        if args.check is not None:
            compare(args.check.read_bytes(), expected)
        if args.emit:
            sys.stdout.buffer.write(actual)
        else:
            print(f"Verified {len(actual)} bytes from arena word {CURSOR} "
                  "against Build.Client.returned.")
    except (OSError, ValueError, struct.error, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
