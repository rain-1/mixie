"""Check recognition and native generation using production Rattle quotations."""

import argparse
from functools import cache
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mvp"))

import bootstrap
from generate import generate_body
from mix import lower, quoted
from oracle import cases


U64 = 1 << 64
RETURN_SEED = re.compile(
    r'("RattleLanguage.Syntax.return" \("RattleLanguage.Syntax.constant" '
    r'\("RattleLanguage.Syntax.int" "RattleLanguage.Syntax.u64"\) '
    r'\(\\nat )\d+'
)
SHIFT = re.compile(
    r'("RattleLanguage.Syntax.sub" "RattleLanguage.Syntax.strict"\) '
    r'\("RattleLanguage.Syntax.int" "RattleLanguage.Syntax.u64"\) '
    r'\("RattleLanguage.Syntax.copy" \(\\nat 0\)\) '
    r'\("RattleLanguage.Syntax.constant" '
    r'\("RattleLanguage.Syntax.int" "RattleLanguage.Syntax.u64"\) '
    r'\(\\nat )1\)'
)


def replace_seeds(record, seeds):
    values = iter(seeds)
    modified, count = RETURN_SEED.subn(lambda match: match[1] + str(next(values)), record)
    assert count == len(seeds)
    return modified


def check_native(seeds, vectors):
    slots, body = generate_body(seeds)
    with tempfile.TemporaryDirectory() as directory:
        native = bootstrap.native(Path(directory), [(slots, None)], [body])
        sentinel = tuple(range(16))
        arena = (bootstrap.Word * len(sentinel))(*sentinel)
        for (index,), expected in vectors:
            actual = native(arena, index, 123)
            assert actual == expected, (seeds, index, actual, expected)
        assert tuple(arena) == sentinel


def check_listing(name, listing, original_seeds, changed_seeds):
    ident, record = quoted(listing.read_text(), name + "_source", name)
    _, seeds = lower(ident, record)
    assert seeds == original_seeds, (name, seeds)
    check_native(seeds, cases(name))

    changed = replace_seeds(record, changed_seeds)
    _, seeds = lower(ident, changed)
    assert seeds == changed_seeds, (name, seeds)

    @cache
    def expected(index):
        if index < len(changed_seeds):
            return changed_seeds[index]
        return sum(expected(index - offset) for offset in range(1, len(changed_seeds) + 1)) % U64

    check_native(seeds, [((index,), expected(index)) for index in range(101)])

    malformed, count = SHIFT.subn(lambda match: match[1] + "2)", record)
    assert count == 1, (name, count)
    _, rejected = lower(ident, malformed)
    assert rejected is None, (name, rejected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("climbing_listing", type=Path)
    parser.add_argument("strides_listing", type=Path)
    args = parser.parse_args()
    check_listing("climbing", args.climbing_listing, (1, 1), (U64 - 1, 23))
    check_listing("strides", args.strides_listing, (1, 1, 2), (7, U64 - 1, 51))
    print("Climbing and strides matched their oracles and rejected duplicate shifts.")


if __name__ == "__main__":
    main()
