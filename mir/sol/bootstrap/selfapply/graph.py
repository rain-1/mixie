"""Portable graph with complete linked Rattle payload and executable control records."""
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / n) for n in ("linked", "lowering")]
from importer import Node, Unit, link, read_unit, encode_unit, decode_unit
from machine import Machine, Product, slice_arg


def pack(words):
    return struct.pack(f"<{len(words)}Q", *words)


def unpack(blob):
    if len(blob) % 8:
        raise ValueError("partial word")
    return list(struct.unpack(f"<{len(blob)//8}Q", blob))


def describe(instruction):
    # Every instruction has one slot. 0 runs the packed instruction unchanged.
    op, *args = instruction
    if op in ("Assign", "allocate", "Call") and args[0] == 0:
        raise ValueError("first argument must be immutable")
    if op == "Assign" and args[1].kind == "Binary":
        dst, expr = args
        kind, ty, left, right = expr.fields
        if (kind.kind in ("Eq", "Ne") and ty.kind == "Int" and ty.fields[0].kind == "U64"
                and left.kind == "Copy" and right.kind == "Constant"):
            return [1 if kind.kind == "Eq" else 2, dst, left.fields[0], right.fields[1]]
    if op == "branch":
        test, arms, default = args
        if test.kind != "Copy" or set(arms) != {1}:
            raise ValueError("expected a binary conditional")
        return [3, test.fields[0], arms[1], default[0]]
    if op == "goto":
        return [4, 0, args[0][0], 0]
    if op in ("Return", "Unreachable"):
        return [6, 0, 0, 0]
    return [0, 0, 0, 0]


def image(paths, entry):
    units = [read_unit(p) for p in paths]
    table = link(units, entry)
    unit = Unit(units[0].compiler, units[0].type_depth, tuple(table.functions.values()),
                tuple(table.declarations.values()), ())
    payload = encode_unit(unit)
    code = Machine(table).code[table.entry]
    records = [word for ins in code for word in describe(ins)]
    return [4, len(code), 0, 0, table.entry, len(payload), *records,
            *unpack(payload + bytes(-len(payload) % 8))]


def successors(pc, record):
    op, _, a, b = record
    if op == 3:
        return (a, b)
    if op == 4:
        return (a,)
    return () if op in (6, 7) else (pc + 1,)


class Graph:
    def __init__(self, words):
        if len(words) < 10:
            raise ValueError("missing graph")
        version, count, bound, fixed, ident, size = words[:6]
        start = 6 + count * 4
        if (version != 4 or bound not in (0, 1) or (not bound and fixed)
                or start + (size + 7) // 8 != len(words)):
            raise ValueError("invalid graph framing")
        blob = pack(words[start:])
        if any(blob[size:]):
            raise ValueError("nonzero padding")
        unit = decode_unit(blob[:size])
        entry = unit.functions[0]
        if entry.id != ident or entry.value.fields[1][0].fields[0].kind != "U64":
            raise ValueError("invalid graph entry")
        table = link([unit], entry.name)
        self.machine = Machine(table)
        code = self.machine.code[ident]
        if count != len(code):
            raise ValueError("graph count")
        original = [describe(ins) for ins in code]
        records = [words[i:i+4] for i in range(6, start, 4)]
        self.fixed = fixed if bound else None
        self.folds = []
        self.pruned = 0
        # Independently validate the returned edits. A branch may only be
        # changed if every incoming path executes the preceding comparison.
        incoming = {target for i, rec in enumerate(original) if rec[0] in (3, 4)
                    for target in successors(i, rec)}
        reached = set()
        todo = [0]
        while todo:
            pc = todo.pop()
            if pc in reached:
                continue
            if pc >= count:
                raise ValueError("control transfer outside body")
            reached.add(pc)
            rec, old = records[pc], original[pc]
            op, dst, arg, value = rec
            if rec != old:
                if not bound:
                    raise ValueError("edit on unbound image")
                if op == 5 and old[0] in (1, 2) and old[2] == 0:
                    if rec != [5, old[1], 0, int((fixed == old[3]) == (old[0] == 1))]:
                        raise ValueError("incorrect comparison")
                    bool_ty = Node("Bool", (), 0, "Ty")
                    val = Node("Constant", (bool_ty, value), 0, "Operand")
                    code[pc] = ("Assign", dst, Node("Operand", (val,), 0, "Rvalue"))
                elif op == 4 and old[0] == 3 and pc > 0 and pc not in incoming:
                    prev = records[pc-1]
                    if (prev[:2] != [5, old[1]] or pc-1 not in reached
                            or rec != [4, 0, old[2 if prev[3] else 3], 0]):
                        raise ValueError("unjustified jump")
                    self.folds.append(pc)
                    code[pc] = ("goto", [arg])
                else:
                    raise ValueError("unsupported reachable edit")
            todo.extend(successors(pc, rec))
        for pc in set(range(count)) - reached:
            if records[pc] == [7, 0, 0, 0] and bound:
                code[pc] = ("Unreachable",)
                self.pruned += 1
            elif records[pc] != original[pc]:
                raise ValueError("invalid unreachable record")
        self.words = words

    def run(self, *args):
        if self.fixed is not None:
            args = (self.fixed, *args)
        return self.machine.run(*args, limit=20000000)

    def invoke(self, packet, capacity=16384):
        if self.fixed is None:
            raise ValueError("missing optimizer policy")
        if packet[0] == 3:
            Graph(packet[3:])
            capacity = min(capacity, len(packet)-3)
        else:
            capacity = min(capacity, 2048)
        out = slice_arg([97] * capacity, False)
        scratch = [slice_arg([0] * n, False) for n in (capacity, 512, 32, 4096, 4096)]
        result = self.run(slice_arg(packet), out, *scratch)
        status, count = result.fields
        data = out.fields[0].get()
        if count > capacity or status and count or any(v != 97 for v in data[count:]):
            raise ValueError("invalid transactional cursor")
        return status, list(data[:count])

    def emit(self, request):
        return self.invoke(request.to_words())
