"""Exercise both returned optimizers on clients outside the bootstrap closure."""
import json
import sys
from pathlib import Path

from compile import OUT, RATTLE, HERE, compile_units
from graph import Graph, unpack, slice_arg
from stages import native, request, install
sys.path.insert(0, str(HERE.parent / "residual"))
from runner import decode, evaluate, Program, Span, SpecializationRequest, WORDS
from reference import evaluate as reference


def reject(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("invalid graph accepted")


def check():
    source, first, second = [Graph(unpack((OUT / f"s{i}.bin").read_bytes())) for i in range(3)]
    packet = request(source.words)
    for stage in (first, second):
        if stage.fixed != 1 or len(stage.folds) < 2:
            raise ValueError("policy branches survived")
        if stage.invoke(request(stage.words)) != (0, stage.words):
            raise ValueError("respecialization changed residual")
        if stage.invoke(packet, len(source.words) - 1) != (3, []):
            raise ValueError("short output")
        if stage.invoke(request(source.words, fuel=1)) != (6, []):
            raise ValueError("fuel exhausted")
    if native(packet, 0) != (5, []):
        raise ValueError("policy refusal")
    changed = first.words.copy()
    jump = 6 + 4 * first.folds[0]
    changed[jump + 2] += 1
    reject(lambda: Graph(changed))
    reject(lambda: install("invalid.bin", source.words, 1, (0, first.words[:-1])))
    reject(lambda: install("invalid.bin", source.words, 1, (0, first.words + [0])))
    reject(lambda: install("invalid.bin", source.words, 2, (0, first.words)))
    directory = OUT / "clients"
    compile_units(directory, [("core", RATTLE / "rattle/library/core/src/lib.rt"),
                              ("clients", HERE / "clients.rt")])
    from graph import image
    total = 0
    for name in ("price", "filter"):
        words = image([directory / "core.mir", directory / "clients.mir"], "clients::" + name)
        original = Graph(words)
        for fixed in (3, 7):
            req = request(words, fixed)
            outcomes = [native(req), first.invoke(req), second.invoke(req)]
            if not outcomes[0] == outcomes[1] == outcomes[2]:
                raise ValueError("different client bytes")
            residuals = [install(f"{name}-{fixed}-{i}.bin", words, fixed, result)
                         for i, result in enumerate(outcomes)]
            for x in (0, 1, 11, 12, 45, 2**64 - 1):
                if name == "price":
                    status = 0 if fixed != 7 else 5 if not x else 4 if x + 9 >= 2**64 else 0
                    value = x if fixed != 7 else x + 9
                else:
                    status = 5 if fixed != 3 else 2 if x < 12 else 0
                    value = x - 12
                for target in [original, *residuals]:
                    out = slice_arg([97, 98], False)
                    args = (fixed, x, out) if target is original else (x, out)
                    if target.run(*args) != status or out.fields[0].get() != (97 if status else value, 98):
                        raise ValueError("client behavior changed")
                    total += 1
    # Change the dynamic B1 program and its static inputs after stage creation.
    for delta in (0, 4, 2**64 - 1):
        program = Program(("word",), 1, 3, (
            ("static", 1, 0), ("branch", 1, 2, 5), ("add", 2, 0, 1),
            ("emit", 2), ("return", 2), ("refuse",)))
        req = SpecializationRequest(program, ((0, delta),), 100000, 1)
        results = [native(req.to_words()), first.emit(req), second.emit(req)]
        if not results[0] == results[1] == results[2]:
            raise ValueError("different B1 bytes")
        for status, words in results:
            linked = decode(words)
            if status or linked.request != req:
                raise ValueError("invalid B1 response")
            for x in (0, 7, 2**64 - 1):
                left = [97] * WORDS
                right = left.copy()
                spans = (Span(0, 1), Span(4, 1))
                a = evaluate(linked, (), (x,), left, *spans, steps=8)
                b = reference(program, (delta,), (x,), right, *spans, steps=8)
                if a != b or left != right:
                    raise ValueError("B1 mismatch")
                total += 1
    report = dict(behavior_checks=total, stable=first.words == second.words,
                  entry_slots=source.words[1], image_words=len(source.words),
                  folded=first.folds, unreachable=first.pruned)
    print(json.dumps(report))
    (OUT / "checks.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    check()
