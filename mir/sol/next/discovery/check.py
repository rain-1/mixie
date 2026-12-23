#!/usr/bin/env python3
"""Recognize strict inversion counting and propose a merge-based residual."""

import argparse
from itertools import product
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TOKEN = re.compile(r";[^\n]*|[()]|[^\s();]+")
IDENTIFIER = re.compile(r"[a-zA-Z][a-zA-Z0-9-]*\Z")
SYNTAX = {"begin", "define", "if", "null?", "+", "<", "car", "cdr"}


def parse(source):
    """Read the small parenthesized subset accepted by this recognizer."""
    forms = []
    stack = [forms]
    for token in TOKEN.findall(source):
        if token.startswith(";"):
            continue
        if token == "(":
            child = []
            stack[-1].append(child)
            stack.append(child)
        elif token == ")":
            if len(stack) == 1:
                return None
            stack.pop()
        else:
            stack[-1].append(token)
    if len(stack) == 1 and len(forms) == 1:
        return forms[0]
    return None


def discover(source):
    """Return the source entry name for a structurally matched module."""
    match parse(source):
        case ["begin", ["define", [_, _, _], _] as helper,
              ["define", [_, _], _] as entry]:
            pass
        case ["begin", ["define", [_, _], _] as entry,
              ["define", [_, _, _], _] as helper]:
            pass
        case _:
            return None

    _, [scan, tail, pivot], scan_body = helper
    _, [count, xs], count_body = entry
    bindings = (scan, tail, pivot, count, xs)
    if any(not isinstance(name, str) or not IDENTIFIER.fullmatch(name)
           or name in SYNTAX for name in bindings):
        return None
    if scan == count or tail == pivot or {scan, count} & {tail, pivot, xs}:
        return None

    expected_scan = [
        "if", ["null?", tail], "0",
        ["+", ["if", ["<", ["car", tail], pivot], "1", "0"],
         [scan, ["cdr", tail], pivot]],
    ]
    expected_count = [
        "if", ["null?", xs], "0",
        ["+", [scan, ["cdr", xs], ["car", xs]], [count, ["cdr", xs]]],
    ]
    if scan_body == expected_scan and count_body == expected_count:
        return count
    return None


def propose(source):
    entry = discover(source)
    if entry is None:
        return None
    return f";; Candidate for {entry}\n{(HERE / 'count.ss').read_text()}"


def scheme_command():
    local = ROOT / ".tools/chez/usr"
    for boot in sorted(local.glob("lib/csv*/*/scheme.boot")):
        return [str(local / "bin/chezscheme"), "-b", str(boot)]
    return ["chezscheme"]


def check():
    source = (ROOT / "challenges/inversions.scm").read_text()
    renamed = """
      (begin
        (define (pairs remaining)
          (if (null? remaining) 0
              (+ (below (cdr remaining) (car remaining))
                 (pairs (cdr remaining)))))
        (define (below rest key)
          (if (null? rest) 0
              (+ (if (< (car rest) key) 1 0) (below (cdr rest) key)))))
    """
    proposal = propose(source)
    renamed_proposal = propose(renamed)
    if proposal is None or not proposal.startswith(";; Candidate for inversions\n"):
        raise ValueError("missed the repository inversion challenge")
    if renamed_proposal is None or not renamed_proposal.startswith(";; Candidate for pairs\n"):
        raise ValueError("missed the renamed inversion challenge")
    if proposal.split("\n", 1)[1] != renamed_proposal.split("\n", 1)[1]:
        raise ValueError("renaming changed the proposed implementation")
    negatives = {
        "frequency": (ROOT / "examples/frequency.scm").read_text(),
        "mismatches": (ROOT / "challenges/mismatches.scm").read_text(),
        "non-strict": source.replace("(< ", "(<= "),
        "reversed comparison": source.replace("(< (car xs) item)", "(< item (car xs))"),
        "wrong tail": source.replace("(smaller (cdr xs) (car xs))",
                                     "(smaller xs (car xs))"),
        "primitive shadowing": source.replace("item", "car"),
        "recursive binding shadowing": source.replace("item", "smaller"),
        "additional form": source + "(display 1)",
        "incomplete source": source.rstrip()[:-1],
    }
    for name, candidate in negatives.items():
        if candidate == source:
            raise ValueError(f"{name}: negative case failed to modify source")
        if propose(candidate) is not None:
            raise ValueError(f"{name}: unexpectedly proposed a replacement")

    vectors = [xs for size in range(8) for xs in product((-1, 0, 1), repeat=size)]
    vectors += [
        tuple(range(256)),
        tuple(range(256, 0, -1)),
        (10**100, -10**100, 0, 10**100, -10**100),
    ]
    assertions = []
    for xs in vectors:
        expected = sum(left > right for i, left in enumerate(xs) for right in xs[i + 1:])
        values = " ".join(map(str, xs))
        assertions.append(
            f"""(let ((xs '({values})))
                  (unless (= (inversions xs) (pairs xs) (discovered-count xs) {expected})
                    (error 'inversions "count mismatch" xs)))"""
        )
    with TemporaryDirectory(prefix="mixie-discovery-") as directory:
        script = Path(directory) / "check.ss"
        script.write_text("\n".join(
            [source, renamed, proposal, *assertions]
        ))
        subprocess.run([*scheme_command(), "--script", str(script)], check=True)
    print(f"2 shapes detected, {len(negatives)} rejected, {len(vectors)} cases agreed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--propose", type=Path, help="emit a standalone Scheme candidate")
    args = parser.parse_args()
    if args.propose is None:
        check()
        return
    proposal = propose(args.propose.read_text())
    if proposal is None:
        parser.exit(1, "No strict-inversion pattern found\n")
    print(proposal, end="")


if __name__ == "__main__":
    main()
