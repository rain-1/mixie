"""Check the exact closure returned by specializing an S graph on an image."""

FUEL = 1_000_000


def validate(words, source, operand):
    """Raise ValueError unless the closure binds source to the requested operand."""
    if len(source) < 10 or source[0] != 4 or source[2:4] != [0, 0]:
        raise ValueError("expected an unbound S graph")
    count = source[1]
    end = 6 + 4 * count
    if count <= 0 or source[5] <= 0 or end + (source[5] + 7) // 8 != len(source):
        raise ValueError("invalid source graph frame")
    if len(operand) < 5 or operand[0] not in (1, 4):
        raise ValueError("invalid static operand")

    if operand[0] == 1:
        slots = operand[1]
        if (len(operand) > 1024 or not 0 <= slots <= min(32, len(operand) - 5)
                or any(operand[5:5 + slots])):
            raise ValueError("invalid interpreter signature")
        tag = 2
        operand_size = 5 + len(operand) + 3 * slots
    else:
        tag = 4
        operand_size = len(operand)

    operand_at = 3 + len(source)
    if (len(words) != operand_at + operand_size
            or words[:3] != [5, len(source), operand_size]):
        raise ValueError("invalid closure frame")
    if words[3:9] != [4, count, 1, tag, source[4], source[5]]:
        raise ValueError("closure graph header differs from the requested binding")
    if words[3 + end:operand_at] != source[end:]:
        raise ValueError("closure contains a different source payload")

    if tag == 4:
        if words[operand_at:] != operand:
            raise ValueError("closure contains a different static graph")
    else:
        image_at = operand_at + 5
        holes_at = image_at + len(operand)
        if (words[operand_at:image_at] != [1, FUEL, 1, len(operand), slots]
                or words[image_at:holes_at] != operand):
            raise ValueError("closure contains a different prepared interpreter")
        for slot in range(slots):
            at = holes_at + 3 * slot
            if words[at:at + 3] != [slot, 1, 0]:
                raise ValueError("invalid interpreter template hole")

    records = [source[i:i + 4] for i in range(6, end, 4)]
    targets = set()
    for op, _, a, b in records:
        if not 0 <= op <= 6 or op == 5:
            raise ValueError("invalid unbound source opcode")
        if op in (3, 4):
            targets.add(a)
        if op == 3:
            targets.add(b)
    if any(not 0 <= target < count for target in targets):
        raise ValueError("invalid source graph target")

    # Traverse the required control flow from the source records. Returned
    # records never determine which instructions the validator examines.
    reached = set()
    pending = [0]
    while pending:
        pc = pending.pop()
        if pc in reached:
            continue
        if pc >= count:
            raise ValueError("source graph falls through its end")
        reached.add(pc)
        op, dst, a, b = records[pc]
        expected = records[pc]
        if op in (1, 2) and a == 0:
            expected = [5, dst, 0, int((tag == b) == (op == 1))]
        if op == 3 and pc > 0 and pc not in targets:
            pred_op, pred_dst, pred_a, pred_b = records[pc - 1]
            if pred_op in (1, 2) and pred_dst == dst and pred_a == 0:
                target = a if (tag == pred_b) == (pred_op == 1) else b
                expected = [4, 0, target, 0]
        at = 9 + 4 * pc
        if words[at:at + 4] != expected:
            raise ValueError(f"unexpected closure instruction at {pc}")
        if expected[0] == 4:
            pending.append(expected[2])
        elif op == 3:
            pending.extend((a, b))
        elif op != 6:
            pending.append(pc + 1)

    for pc in range(count):
        at = 9 + 4 * pc
        if pc not in reached and words[at:at + 4] != [7, 0, 0, 0]:
            raise ValueError(f"closure did not prune unreachable instruction {pc}")
