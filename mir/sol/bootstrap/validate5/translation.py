"""Lockstep validation for fully bound, call-free B1 residual packets."""

from collections import deque
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "semantics"))
from reference import MAX_WORD, WORDS, Program, word


UNKNOWN = None
NONZERO = object()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def raw_words(values, name):
    require(isinstance(values, (list, tuple)) and all(map(word, values)),
            f"invalid {name} words")
    return tuple(values)


def decode(image, args, packet):
    source = Program.from_words(image)
    require(source.static == ("word",) * len(args), "unsupported or unbound static signature")
    request = (1, 1000000, 1, len(image), len(args), *image,
               *(value for slot, arg in enumerate(args) for value in (slot, 1, arg)))
    size = len(request)
    require(size <= WORDS and packet[:3] == (2, size, 1), "invalid single-variant packet header")
    require(packet[3:3 + size] == request, "packet does not identify issued request")
    variant = packet[3 + size:]
    require(variant and variant[0] == len(variant) - 1, "invalid variant length")
    target = Program.from_words(variant[1:])
    require((source.static, source.inputs, source.registers, len(source.code)) ==
            (target.static, target.inputs, target.registers, len(target.code)),
            "variant changed source signature")
    require(all(row[0] != "call" for row in source.code + target.code), "unsupported call")
    return source, target


def known(value):
    return type(value) is int


def nonzero(value):
    return value is NONZERO or (known(value) and value != 0)


def join(left, right):
    if left == right:
        return left
    if nonzero(left) and nonzero(right):
        return NONZERO
    return UNKNOWN


def put(state, register, value):
    return state[:register] + (value,) + state[register + 1:]


def continuations(pc, row, state, args):
    """Overapproximate successful continuations of one concrete B1 step."""
    op, *operands = row
    if op in ("return", "refuse"):
        return ()
    if op == "jump":
        return ((operands[0], state),)
    if op == "branch":
        selector, yes, no = operands
        condition = state[selector]
        if condition is UNKNOWN:
            return ((yes, put(state, selector, NONZERO)), (no, put(state, selector, 0)))
        return ((yes if nonzero(condition) else no, state),)
    if op == "emit":
        return ((pc + 1, state),)
    destination = operands[0]
    value = UNKNOWN
    if op == "const":
        value = operands[1]
    elif op == "static":
        value = args[operands[1]]
    elif op in ("add", "eq"):
        lreg, rreg = operands[1:]
        left, right = state[lreg], state[rreg]
        if op == "add":
            if known(left) and known(right):
                value = left + right
                if value > MAX_WORD:
                    return ()
            elif nonzero(left) or nonzero(right):
                value = NONZERO
        elif lreg == rreg:
            value = 1
        elif known(left) and known(right):
            value = int(left == right)
        elif (left == 0 and nonzero(right)) or (right == 0 and nonzero(left)):
            value = 0
    else:
        require(op == "load", "unsupported transfer")
    return ((pc + 1, put(state, destination, value)),)


def invariant(source, args):
    """Compute entry facts to a fixed point, including backedges and joins."""
    entry = (UNKNOWN,) * source.inputs + (0,) * (source.registers - source.inputs)
    states = {0: entry}
    pending = deque([0])
    queued = {0}
    while pending:
        pc = pending.popleft()
        queued.remove(pc)
        for successor, outgoing in continuations(pc, source.code[pc], states[pc], args):
            previous = states.get(successor)
            merged = outgoing if previous is None else tuple(map(join, previous, outgoing))
            if previous != merged:
                states[successor] = merged
                if successor not in queued:
                    queued.add(successor)
                    pending.append(successor)
    return states


def verify(image, args, words):
    """Validate raw words against the fully bound B1 translation contract."""
    image = raw_words(image, "image")
    args = raw_words(args, "argument")
    words = raw_words(words, "packet")
    source, target = decode(image, args, words)
    states = invariant(source, args)
    for pc, (original, residual) in enumerate(zip(source.code, target.code)):
        state = states.get(pc)
        if original != residual:
            op, *operands = original
            if op == "static":
                valid = residual == ("const", operands[0], args[operands[1]])
            elif op == "branch" and state is not None:
                selector, yes, no = operands
                condition = state[selector]
                valid = (yes == no or condition is not UNKNOWN) and residual == (
                    "jump", yes if nonzero(condition) else no)
            else:
                valid = False
            require(valid, f"unjustified {op} rewrite at pc {pc}")
        if state is None:
            continue
        # The local instruction check preserves faults, writes and step count.
        # Check both sides' successful transfers are covered by the invariant.
        for row in (original, residual):
            for successor, outgoing in continuations(pc, row, state, args):
                covered = states.get(successor)
                require(covered is not None and tuple(map(join, covered, outgoing)) == covered,
                        f"reachable state escapes invariant at pc {pc}")
