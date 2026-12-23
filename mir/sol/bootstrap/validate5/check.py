"""Validate all sealed accumulator and stack B1 outputs and run negative checks."""

import argparse
import json
from pathlib import Path
import re
import sys

from translation import MAX_WORD, Program, require, verify

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "freeze"))
from freeze_store import Store


STAGES = ("first", "second", "third")


def rejects(image, args, words, reason):
    try:
        verify(image, args, words)
    except ValueError as error:
        require(reason in str(error), f"unexpected rejection: {error}")
    else:
        raise ValueError(f"mutation accepted: {reason}")


def packet(source, args, target):
    image = source.to_words()
    request = [1, 1000000, 1, len(image), len(args), *image]
    for slot, value in enumerate(args):
        request.extend((slot, 1, value))
    residual = target.to_words()
    return [2, len(request), 1, *request, len(residual), *residual]


def focused_checks():
    # The selector has one reaching definition on each arm. The first
    # rewrite needs agreement at the join, regardless of worklist order.
    source = Program(("word",), 1, 3, (
        ("branch", 0, 1, 3), ("static", 1, 0), ("jump", 4),
        ("const", 1, 9), ("branch", 1, 5, 6), ("return", 1), ("refuse",),
    ))
    args = [9]
    code = source.code[:4] + (("jump", 5),) + source.code[5:]
    target = Program(source.static, source.inputs, source.registers, code)
    verify(source.to_words(), args, packet(source, args, target))

    conflict = Program(source.static, 1, 3, source.code[:3] + (("const", 1, 0),) + source.code[4:])
    conflict_target = Program(source.static, 1, 3, conflict.code[:4] + code[4:])
    rejects(conflict.to_words(), args, packet(conflict, args, conflict_target), "branch rewrite")

    # A loop revisits the selector with a changed value after the initial pass.
    loop = Program((), 0, 1, (
        ("branch", 0, 3, 1), ("const", 0, 1), ("jump", 0), ("return", 0),
    ))
    bad_loop = Program((), 0, 1, (("jump", 1), *loop.code[1:]))
    rejects(loop.to_words(), [], packet(loop, [], bad_loop), "branch rewrite")
    verify(loop.to_words(), [], packet(loop, [], loop))

    effects = Program((), 0, 2, (
        ("load", 0, 0), ("emit", 0), ("const", 1, MAX_WORD),
        ("add", 0, 0, 1), ("return", 0),
    ))
    verify(effects.to_words(), [], packet(effects, [], effects))
    for pc, replacement in ((0, ("const", 0, 0)), (1, ("jump", 2)),
                            (3, ("const", 0, 0)), (4, ("refuse",))):
        code = effects.code[:pc] + (replacement,) + effects.code[pc + 1:]
        bad = Program((), 0, 2, code)
        rejects(effects.to_words(), [], packet(effects, [], bad), "rewrite")

    # A valid static rewrite must preserve the bound word even on dead rows.
    bad_static = Program(source.static, 1, 3, code=(
        source.code[0], ("const", 1, 8), *source.code[2:],
    ))
    rejects(source.to_words(), args, packet(source, args, bad_static), "static rewrite")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory
    manifest_path = directory / "manifest.json"
    require(manifest_path.is_file(), "missing sealed manifest")
    store = Store(directory)
    artifacts = json.loads(manifest_path.read_bytes())["artifacts"]
    count = 0
    for family in ("acc", "stack"):
        image = store.get(family)
        names = {name for name in artifacts
                 if re.fullmatch(rf"{family}_[0-9]+_(program|first|second|third)", name)}
        prefixes = sorted({name.rsplit("_", 1)[0] for name in names})
        require(prefixes, f"missing {family} targets")
        for prefix in prefixes:
            require(all(f"{prefix}_{name}" in names for name in ("program", *STAGES)),
                    f"incomplete sealed target group {prefix}")
            args = store.get(prefix + "_program")
            for stage in STAGES:
                words = store.get(f"{prefix}_{stage}")
                verify(image, args, words)
                count += 1
            rejects(image, args, words + [0], "variant length")
            rejects(image, args, words[:2] + [2] + words[3:], "packet header")
            wrong_args = [args[0] ^ 1, *args[1:]] if args else [0]
            rejects(image, wrong_args, words, "issued request" if args else "static signature")
    focused_checks()
    print(f"PASS {count} sealed B1 translations and mutation checks")


if __name__ == "__main__":
    main()
