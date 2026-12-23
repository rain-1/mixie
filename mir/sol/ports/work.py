"""Model work in the production Rattle source on historical shared inputs."""

from math import comb


BINARY_SUFFIX = {
    "pair-or-pay", "segment-products", "stair-cost", "take-ends-of-pair"
}
CONDITIONAL_SUFFIX = {"broken-bridge", "decode-digits", "tilings-with-holes"}


def suffix_calls(name, inputs):
    # Base entries count as calls. Each other entry counts its own call
    # and adds the full subtree for every child executed by the source.
    next_calls = after_next_calls = 1
    for index in range(len(inputs) - 2, -1, -1):
        first, second = inputs[index], inputs[index + 1]
        if ((name == "broken-bridge" and first == 1)
                or (name == "decode-digits" and first == 0)):
            current_calls = 1
        else:
            current_calls = 1 + next_calls
            take_pair = (
                name in BINARY_SUFFIX or name == "broken-bridge"
                or name == "decode-digits" and first * 10 + second <= 26
                or name == "tilings-with-holes" and first != 1 and second != 1
            )
            if take_pair:
                current_calls += after_next_calls
        next_calls, after_next_calls = current_calls, next_calls
    return next_calls


def work_counts(name, inputs):
    """Count recurrence entries (including base cases and the root), or loop bodies.

    The counts describe source control flow on the shared inputs. For wrappers
    that delegate to a recursive helper, only helper entries are counted.
    """
    if name == "nonadjacent":
        return {"method": "source_model", "loop_iterations": len(inputs)}
    if name == "paths":
        x, y = inputs
        # The full binary call tree has one leaf per route.
        calls = 2 * comb(x + y, x) - 1
    elif name == "delannoy":
        x, y = inputs
        # The full ternary call tree has one leaf per route.
        leaves = sum(comb(x, k) * comb(y, k) * 2**k for k in range(min(x, y) + 1))
        calls = (3 * leaves - 1) // 2
    elif name in BINARY_SUFFIX or name in CONDITIONAL_SUFFIX:
        calls = suffix_calls(name, inputs)
    else:
        raise ValueError(f"unknown port {name!r}")
    return {"method": "source_model", "recurrence_calls": calls}
