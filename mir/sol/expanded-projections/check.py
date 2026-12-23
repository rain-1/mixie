"""Exercise the packed projection chain on a stateful Words client."""
import ctypes
import os
import runpy
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "mvp"))

import backend
import bootstrap
from compile import FLAGS, MIR, function_table, recheck, run
from frontend import need
from tree_machine import interpreter

OUT = MIR.parent / "out/expanded-projections"
CLAIMS = ("packed", "booted", "projections", "fixed", "derives", "genuine",
          "works", "executed", "identical", "validated")
CASES = (
    (0, 3, (11, 12, 13)),
    (5, 3, (1, 3, 5, 2, 8, 77)),
    (4, 0, (0, 5, 2, 8, 77)),
    (3, 20, (1, 2, 3, 77)),
    (3, (1 << 64) - 1, (0, (1 << 64) - 1, 42, 77)),
    (256, 1 << 63, ((1 << 63) - 1, 1 << 63, (1 << 63) + 1, (1 << 64) - 1)
     * 64 + (37, 91)),
    (255, 1 << 63, ((1 << 63) - 1, 1 << 63, (1 << 63) + 1, (1 << 64) - 1)
     * 64 + (37, 91)),
)


def compare(interpreted, residual):
    for n, threshold, data in CASES:
        memory = (bootstrap.Word * bootstrap.LIMIT)()
        memory[:len(data)] = data
        expected = memory[:]
        expected[:n] = [max(value - threshold, 0) for value in data[:n]]
        count = sum(value >= threshold for value in data[:n])
        for implementation, run in (("interpreter", interpreted), ("residual", residual)):
            copy = type(memory).from_buffer_copy(memory)
            actual_count = run(copy, n, threshold)
            case = f"{implementation}, n={n}, threshold={threshold}"
            need(actual_count == count, f"{case}: returned {actual_count}, expected {count}")
            need(copy[:] == expected, f"{case}: memory differs from expected")
        print(f"n={n}, threshold={threshold}: return {count}, memory matched", flush=True)


def source_vm(dest, program, env):
    handlers = bootstrap.normal(MIR / "src/Words.antt", "sample", env)
    bytecode = dest / "program.c"
    bytecode.write_text(backend.bytecode(program))
    vm = dest / "vm.c"
    vm.write_text(backend.vm(backend.decode(handlers)) + """
W entry(W *mem, W x, W y) {
    return interpret(program, 0, mem, x, y);
}
""")
    library = dest / "source.so"
    run(*FLAGS, "-fPIC", "-shared", bytecode, vm, "-o", library)
    entry = ctypes.CDLL(str(library)).entry
    entry.argtypes = [ctypes.POINTER(bootstrap.Word), bootstrap.Word, bootstrap.Word]
    entry.restype = bootstrap.Word
    return entry


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=OUT))
    print(root, flush=True)
    cache = str(root / "cache")
    env = dict(os.environ, ANTT_CACHE_DIR=cache)
    evaluator = bootstrap.certify(root / "evaluator", MIR / "mvp/mixie.word", env)
    reference = interpreter(evaluator.table)
    native = bootstrap.native(root / "evaluator", evaluator.program, evaluator.table)
    client = bootstrap.certify(root / "client", HERE / "memory.word", env, reference)

    for build in (evaluator, client):
        replay = bootstrap.Machine(native)
        need(bootstrap.bootstrap(replay, build.trees) == build.snapshot_proof
             and bytes(replay.mem) == bytes(build.machine.mem),
             "native projection replay changed the arena")
    residual = bootstrap.native(root / "client", client.program, client.table)
    compare(source_vm(root / "client", client.program, env), residual)

    chain = runpy.run_path(str(HERE.parent / "projection-chain/check.py"))
    chain_claims = chain["extend"](root, evaluator, client, env)
    # This additional equality pins the native differential test to the table
    # read back from execution. It supplies no inputs to that execution.
    proof = root / "chain/src/Lib.antt"
    literal = function_table(client.program, client.table).split("output = ", 1)[1]
    with proof.open("a") as out:
        out.write(f"""
pub native-table : compiled-client ≡ {literal.strip()}
native-table = refl
""")
    run("antt", "check", "--step-limit", str(bootstrap.REPLAY_STEPS), proof.parent, env=env)
    chain_claims += bootstrap.proof_names(root / "chain", ["native-table"])
    evaluator_claims = bootstrap.proof_names(root / "evaluator",
        ["matches", "universal", "series", "linked", "sound", "projections-upstream"])
    recheck(cache, [root / "evaluator", root / "client"],
            extra=CLAIMS, include=evaluator_claims + chain_claims,
            step_limit=bootstrap.REPLAY_STEPS, axiom_free=True)
    mutations = runpy.run_path(str(HERE.parent / "projection-chain/mutations.py"))
    mutations["test"](root / "chain", env)


if __name__ == "__main__":
    main()
