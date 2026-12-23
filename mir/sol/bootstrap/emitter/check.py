"""Compare complete linked output and transactional failures in production Rattle."""
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "out/emitter2"
sys.path.insert(0, str(HERE.parent / "semantics"))
from reference import OP_NAMES, Program


def packet(image, bindings, variants, steps=100_000):
    words = image.to_words()
    result = [1, steps, variants, len(words), len(bindings), *words]
    for slot, binding in bindings:
        payload = binding.to_words() if isinstance(binding, Program) else [binding]
        result.extend([slot, len(payload), *payload])
    return result


def variant(image, rewrites):
    words = image.to_words()[:5 + len(image.static)]
    for pc, (op, *operands) in enumerate(image.code):
        if pc in rewrites:
            words.extend(rewrites[pc])
        else:
            instruction = OP_NAMES.index(op)
            words.extend([instruction, len(operands), *operands])
    return [len(words), *words]


def linked(request, variants):
    return [2, len(request), len(variants), *request,
            *(word for record in variants for word in record)]


def cases():
    fixture = json.loads((HERE.parent / "semantics/fixtures.json").read_text())
    recursive = Program.from_json(fixture["images"]["self_forward"])
    recur_packet = packet(recursive, [(0, recursive)], 8)
    recur = linked(recur_packet, [variant(recursive, {2: [11, 6, 1, 0, 0, 1, 0, 0]})])
    yield recur_packet, 0, recur, len(recur)
    yield recur_packet, 3, [], len(recur) - 1
    yield packet(recursive, [(0, recursive)], 0), 6, [], len(recur)
    yield packet(recursive, [(0, recursive)], 8, steps=1), 6, [], len(recur)

    callee = Program.from_json(fixture["images"]["static_client"])
    caller = Program(("program", "word", "word"), 1, 2, (
        ("call", 1, 0, 0, 1, 1),
        ("call", 1, 0, 0, 1, 2),
        ("call", 1, 0, 0, 1, 1),
        ("return", 1),
    ))
    bindings = [(0, callee), (1, 7), (2, 8)]
    call_7 = [11, 6, 1, 0, 0, 1, 1, 1]
    call_8 = [11, 6, 1, 0, 0, 1, 2, 2]
    first = variant(callee, {0: [0, 2, 1, 7]})
    second = variant(callee, {0: [0, 2, 1, 8]})
    request = packet(caller, bindings, 3)
    residual = linked(request, [variant(caller, {0: call_7, 1: call_8, 2: call_7}), first, second])
    yield request, 0, residual, len(residual) + 2
    request = packet(caller, bindings, 2)
    residual = linked(request, [variant(caller, {0: call_7, 2: call_7}), first])
    yield request, 0, residual, len(residual)

    dispatch = Program(("word",), 1, 2, (
        ("static", 1, 0), ("branch", 1, 2, 4), ("branch", 0, 3, 4),
        ("return", 0), ("refuse",),
    ))
    request = packet(dispatch, [(0, 9)], 1)
    residual = linked(request, [variant(dispatch, {0: [0, 2, 1, 9], 1: [6, 1, 2]})])
    yield request, 0, residual, len(residual)


def harness():
    lines = ["use emitter::emit_linked;", "fn main() -> u8 {"]
    for i, (request, status, expected, capacity) in enumerate(cases(), 1):
        wanted = [99, *expected, *([99] * (capacity + 1 - len(expected)))]
        lines += [
            "    {",
            f"        let request: [u64; {len(request)}] = {request};",
            f"        let mut output = [99u64; {capacity + 2}];",
            f"        let mut staged = [0u64; {capacity}];",
            "        let mut memo = [91u64; 56];",
            "        let mut bindings = [92u64; 6];",
            "        let mut facts = [93u64; 32];",
            "        let mut analysis_scratch = [94u64; 12];",
            "        let (status, count) = emit_linked(&request,",
            f"            &mut output[1..{capacity + 1}], &mut staged, &mut memo,",
            "            &mut bindings, &mut facts, &mut analysis_scratch);",
            f"        if status != {status} || count != {len(expected)} {{ return {i}; }}",
            f"        let expected = {wanted};",
            "        let mut j = 0;",
            f"        while j < {capacity + 2} {{",
            f"            if output[j] != expected[j] {{ return {i + 32}; }}",
            "            j += 1;",
            "        }",
            "    }",
        ]
    return "\n".join(lines + ["    0", "}", ""])


def main():
    compiler = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()
    rattle = Path(os.environ.get("RATTLE_ROOT", ROOT.parent / "rattle")).resolve()
    OUT.mkdir(parents=True, exist_ok=True)

    def run(step, crate, filename, *args):
        subprocess.run([compiler, step, "--crate-name", crate, "--library-crates", "core",
                        "--threads", "3", "--output", OUT / filename, *args], check=True)

    source = OUT / "cases.rt"
    source.write_text(harness())
    crates = [
        ("core", rattle / "rattle/library/core/src/lib.rt"),
        ("analysis", HERE.parent / "bta/analysis.rt"),
        ("emitter", HERE / "emit.rt"),
        ("cases", source),
    ]
    interfaces = []
    mirs = []
    for crate, path in crates:
        if crate != "cases":
            run("interface", crate, f"{crate}.rti", *interfaces, path)
        run("mir", crate, f"{crate}.mir", *interfaces, path)
        interfaces.extend(["--interface", OUT / f"{crate}.rti"])
        mirs.append(OUT / f"{crate}.mir")
    run("interpret", "cases", "result.txt", *mirs)
    result = (OUT / "result.txt").read_text().splitlines()[0]
    if result != "returned 0":
        raise RuntimeError(f"linked emitter fixture mismatch: {result}")
    print("B3 linked emitter: 7 production Rattle cases passed")


if __name__ == "__main__":
    main()
