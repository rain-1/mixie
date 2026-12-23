"""Check B1 translation validation against edits to sealed bootstrap outputs."""

import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import re
import sys

BOOTSTRAP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BOOTSTRAP / folder) for folder in ("validate5", "residual", "freeze")]

from freeze_store import Store
from runner import decode
from translation import Program, verify


def expect(label, operation, rejection=None):
    try:
        operation()
    except ValueError as error:
        if rejection is None or rejection not in str(error):
            raise AssertionError(f"{label}: unexpected rejection: {error}") from error
    else:
        if rejection is not None:
            raise AssertionError(f"{label}: expected rejection containing {rejection!r}")


def edit(words, index, value):
    return [*words[:index], value, *words[index + 1:]]


def check_packet(store, name, counts):
    family = name.split("_")[0]
    image = store.get(family)
    args = store.get(name.rsplit("_", 1)[0] + "_program")
    words = store.get(name)
    source = Program.from_words(image)
    target = decode(words).variants[0].program
    end = 3 + words[1]

    def packet_case(label, candidate, translation_error=None, decode_error=None):
        expect(f"{name} {label} verify", lambda: verify(image, args, candidate), translation_error)
        expect(f"{name} {label} decode", lambda: decode(candidate), decode_error)
        counts[label] += 1

    def row_case(label, pc, row, translation_error=None, decode_error=None):
        variant = replace(target, code=tuple(edit(target.code, pc, row))).to_words()
        packet_case(label, [*words[:end], len(variant), *variant], translation_error, decode_error)

    packet_case("original", words)
    packet_case("packet version", edit(words, 0, 3), "packet header", "linked header")
    packet_case("variant count", edit(words, 2, 0), "packet header", "linked header")
    packet_case("variant length", edit(words, end, words[end] + 1),
                "variant length", "truncated variant record")
    packet_case("trailing word", [*words, 0], "variant length", "trailing")
    packet_case("request budget", edit(words, 4, words[4] + 1), "issued request")

    binding = 8 + len(image)
    packet_case("request binding value", edit(words, binding + 2, args[0] ^ 1),
                "issued request", "unsupported variant rewrite")
    packet_case("variant signature", edit(words, end + 4, target.registers + 1),
                "changed source signature", "signature differs from source")

    for pc, (original, residual) in enumerate(zip(source.code, target.code)):
        if original[0] == "static" and residual[0] == "const":
            row_case("unfold static", pc, original)
            row_case("wrong bound constant", pc, (*residual[:2], residual[2] ^ 1),
                     "static rewrite", "unsupported variant rewrite")
        if original[0] == "branch" and residual[0] == "jump" and original[2] != original[3]:
            row_case("unfold branch", pc, original)
            other = original[2] if residual[1] == original[3] else original[3]
            row_case("wrong branch arm", pc, ("jump", other), "branch rewrite", "branch rewrite")
        if original[0] == "emit":
            row_case("removed emit", pc, ("jump", pc + 1),
                     "emit rewrite", "unsupported variant rewrite")
        if original[0] == "load":
            row_case("removed load", pc, ("const", original[1], 0),
                     "load rewrite", "unsupported variant rewrite")
        if original[0] == "add":
            row_case("removed checked add", pc, ("const", original[1], 0),
                     "add rewrite", "unsupported variant rewrite")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory
    artifacts = json.loads((directory / "manifest.json").read_bytes())["artifacts"]
    names = sorted(name for name in artifacts
                   if re.fullmatch(r"(acc|stack)_[0-9]+_(first|second|third)", name))
    if {name.split("_")[0] for name in names} != {"acc", "stack"}:
        raise ValueError("expected sealed accumulator and stack outputs")
    counts = Counter()
    store = Store(directory)
    for name in names:
        check_packet(store, name, counts)
    for label in ("wrong bound constant", "wrong branch arm", "removed emit",
                  "removed load", "removed checked add"):
        if not counts[label]:
            raise AssertionError(f"no cases exercised for {label}")
    print(f"PASS {len(names)} sealed packets and {sum(counts.values()) - len(names)} packet edits")
    for label, count in sorted(counts.items()):
        print(f"  {label}: {count}")


if __name__ == "__main__":
    main()
