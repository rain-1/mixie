"""Bypass the hash gate and perturb the in-memory lowered code."""
from check import (analyze, emit, emission, initialization, join, merge,
                   opt, optimize, publication, reachability, template, transfer, worklist)
from symbolic import machine, names


def skip(symbol, pc, proof):
    code = machine.code[names[symbol]]
    saved = code[pc]
    try:
        code[pc] = ("goto", [pc+1])
        proof()
    except AssertionError as error:
        # A SAT counterexample is required. Solver timeout, infeasibility
        # and unexpected interpreter errors must never count as rejection.
        if len(error.args) != 1 or not isinstance(error.args[0], tuple):
            raise
        from z3 import ModelRef
        if not isinstance(error.args[0][1], ModelRef):
            raise
        print(f"PASS counterexample for skipped {symbol} instruction {pc}")
    else:
        raise AssertionError(f"mutation survived at {symbol} {pc}")
    finally:
        code[pc] = saved


for example in (
    (merge, 107, join), (analyze, 434, transfer), (analyze, 513, worklist),
    ("template::compile", 234, template), ("emitter::initialize", 101, initialization),
    (emit, 368, emission), (emit, 646, publication), (opt, 340, optimize),
    (opt, 579, reachability),
):
    skip(*example)
