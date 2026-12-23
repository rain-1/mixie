"""Pin source and machine artifacts and compare actual execution on edge cases."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "futamura"))
from backend import OUT, ROOT, Program, Graph, native, apply, image, pack, slice_arg
from compile import COMPILER
from reference import evaluate, Span, MAX_WORD, WORDS
import runner


def pin():
    recorded = json.loads((HERE.parent / "futamura/results.json").read_text())
    for name, digest in recorded["sources"].items():
        if sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"source differs from reviewed producer: {name}")
    for key, path in (("compiler", COMPILER), ("driver", OUT / "driver"), ("s", OUT / "s.bin")):
        if sha256(path.read_bytes()).hexdigest() != recorded["sha256"][key]:
            raise ValueError(f"unreviewed build of {key}")
    crates = ("core", "analysis", "emitter", "optimizer", "template", "projection")
    linked = image([OUT / f"{name}.mir" for name in crates], "projection::project")
    if pack(linked) != (OUT / "s.bin").read_bytes():
        raise ValueError("the packed graph differs from the lowered production modules")
    return linked


def lower(graph, subject, arg):
    out = slice_arg([97]*32768, False)
    work = slice_arg([31]*65536, False)
    status, n = graph.run(subject[0], slice_arg(subject), slice_arg(arg), out, work).fields
    result = out.fields[0].get()
    if status or n > len(result) or any(x != 97 for x in result[n:]):
        raise AssertionError((status, n))
    return list(result[:n])


def examples():
    # A back edge weakens a known zero, forcing the original branch to survive.
    yield Program((), 1, 2, (("branch", 1, 3, 1), ("const", 1, 1), ("jump", 0), ("return", 1))), []
    yield Program((), 1, 1, (("branch", 0, 0, 1), ("return", 0))), []
    yield Program((), 0, 0, (("jump", 0),)), []
    yield Program((), 0, 0, (("refuse",),)), []
    yield Program(("word",)*32, 0, 2, (("static", 0, 31), ("const", 1, 1), ("emit", 1),
                                     ("add", 0, 0, 1), ("return", 0))), [0]*31+[MAX_WORD]
    yield Program(("word",), 1, 3, (("static", 1, 0), ("load", 2, 0), ("eq", 2, 2, 1),
                                    ("branch", 2, 4, 5), ("emit", 1), ("return", 2))), [17]
    yield Program((), 1, 2, (("branch", 0, 1, 3), ("const", 1, 1), ("jump", 4),
                              ("const", 1, 0), ("branch", 1, 5, 6), ("return", 1), ("refuse",))), []


def replay():
    words = pin()
    graph = Graph(words)
    generator = native(words, words)
    if generator != lower(graph, words, words):
        raise AssertionError("generator mismatch")
    comparisons = 0
    for program, args in examples():
        source = program.to_words()
        compiler = native(words, source)
        if compiler != lower(graph, words, source) or compiler != apply(generator, source):
            raise AssertionError("compiler mismatch")
        packet = native(source, args)
        if packet != lower(graph, source, args) or packet != apply(compiler, args):
            raise AssertionError("target mismatch")
        linked = runner.decode(packet)
        for word in (0, 1, MAX_WORD):
            dynamic = [word]*program.inputs
            for steps, cap in ((0, 1), (2, 1), (19, 0), (19, 1)):
                before = [17]*WORDS
                after = before.copy()
                spans = (Span(0, 1), Span(1, cap))
                left = evaluate(program, args, dynamic, before, *spans, steps=steps)
                right = runner.evaluate(linked, (), dynamic, after, *spans, steps=steps)
                if (left, before) != (right, after):
                    raise AssertionError((source, args, word, steps, left, right))
                comparisons += 1
    print(f"PASS pinned linked MIR, native and generated artifacts, {comparisons} whole-arena comparisons")


if __name__ == "__main__":
    replay()
