"""Check branch rewrites against the original linked B1 contexts."""

from collections import deque


def _entry_states(source, bindings):
    """Compute constants at instruction entry, with None for unknown words.

    Missing rows are unreachable. Loads and calls may return arbitrary words.
    Faults never continue to a branch, so modeling their possible successful
    continuation suffices.
    """
    states = {0: (None,) * source.inputs + (0,) * (source.registers - source.inputs)}
    queue = deque([0])
    pending = {0}
    while queue:
        pc = queue.popleft()
        pending.remove(pc)
        incoming = states[pc]
        op, *args = source.code[pc]
        outgoing = incoming
        successors = (pc + 1,)
        if op in ("const", "static", "add", "eq", "load", "call"):
            destination = args[0]
            value = None
            if op == "const":
                value = args[1]
            elif op == "static":
                value = bindings[args[1]]
            elif op in ("add", "eq"):
                lhs, rhs = (incoming[index] for index in args[1:])
                if lhs is not None and rhs is not None:
                    value = lhs + rhs if op == "add" else int(lhs == rhs)
                    if value >= 1 << 64:
                        continue
            outgoing = incoming[:destination] + (value,) + incoming[destination + 1:]
        elif op == "branch":
            register, nonzero, zero = args
            condition = incoming[register]
            if condition is None:
                successors = (nonzero, zero)
            else:
                successors = (nonzero if condition else zero,)
        elif op == "jump":
            successors = (args[0],)
        elif op in ("return", "refuse"):
            continue

        for successor in successors:
            previous = states.get(successor)
            joined = outgoing if previous is None else tuple(
                before if before == after else None
                for before, after in zip(previous, outgoing)
            )
            if joined != previous:
                states[successor] = joined
                if successor not in pending:
                    queue.append(successor)
                    pending.add(successor)
    return states


def validate(linked):
    """Raise ValueError for unsupported branch rewrites in a decoded envelope."""
    source = linked.request.program
    bound = dict(linked.request.bindings)
    contexts = {0: (source, tuple(bound.get(slot) for slot in range(len(source.static))))}
    pending = deque([0])
    # Decode has already checked that every linked edge agrees on its target
    # context. Follow all structural edges, even those unreachable at runtime.
    while pending:
        index = pending.popleft()
        source, bindings = contexts[index]
        variant = linked.variants[index]
        states = _entry_states(source, bindings)
        for pc, (instruction, residual, target) in enumerate(
            zip(source.code, variant.program.code, variant.targets)
        ):
            op, *args = instruction
            if op == "branch" and instruction != residual:
                register, nonzero, zero = args
                condition = states[pc][register] if pc in states else None
                if condition is None or residual != ("jump", nonzero if condition else zero):
                    raise ValueError(f"unjustified branch rewrite at variant {index}, instruction {pc}")
            if target is not None and target not in contexts:
                _, slot, _, _, *indices = args
                contexts[target] = (bindings[slot], tuple(bindings[i] for i in indices))
                pending.append(target)
