"""Decode and link the production Rattle MIR written by the pinned compiler."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import struct

from schema import ENUMS, STRUCTS


COMPILER = "178810e5606b0129"
MASK64 = (1 << 64) - 1
CHECKSUM_STATE = 0x8F3AD52C69E41B7D
CHECKSUM_WORD = 0xD6B14C937E25A8F7


class ImportError(ValueError):
    """Invalid or unsupported linked MIR."""


@dataclass(frozen=True)
class Node:
    kind: str
    fields: tuple
    offset: int
    wire_type: str


@dataclass(frozen=True)
class Location:
    artifact: str
    offset: int
    source: tuple[str, int, int] | None = None


@dataclass(frozen=True)
class Item:
    id: int
    name: str
    value: Node
    location: Location
    packed: bytes


@dataclass(frozen=True)
class Unit:
    compiler: str
    type_depth: int
    functions: tuple[Item, ...]
    declarations: tuple[Item, ...]
    foreign: tuple[str, ...]


@dataclass(frozen=True)
class Edge:
    caller: int
    callee: int
    location: Location


@dataclass(frozen=True)
class LinkedTable:
    entry: int
    functions: dict[int, Item]
    declarations: dict[int, Item]
    edges: tuple[Edge, ...]


class Reader:
    def __init__(self, data, artifact, offset=0):
        self.data = memoryview(data)
        self.artifact = artifact
        self.offset = offset
        self.position = 0

    @property
    def at(self):
        return self.offset + self.position

    def fail(self, reason):
        raise ImportError(f"{self.artifact}:{self.at}: {reason}")

    def take(self, count):
        end = self.position + count
        if end > len(self.data):
            self.fail("truncated MIR")
        result = self.data[self.position:end]
        self.position = end
        return result

    def number(self, width):
        return int.from_bytes(self.take(width), "little")

    def compact(self):
        short = self.number(1)
        if short != 255:
            return short
        value = self.number(4)
        if value < 255:
            self.fail("noncanonical compact integer")
        return value

    def text(self):
        raw = self.take(self.compact())
        try:
            return bytes(raw).decode("utf-8")
        except UnicodeDecodeError:
            self.fail("invalid UTF-8 name")

    def finish(self):
        if self.position != len(self.data):
            self.fail("trailing bytes")

    def part(self, count):
        start = self.at
        return Reader(self.take(count), self.artifact, start)

    def packed(self, wire_type):
        start = self.at
        if wire_type[0] in "*+=":
            count = self.compact()
            if wire_type[0] == "+" and count != 2:
                self.fail("expected a singleton packed list")
            if count == 0:
                return ()
            elements = self.part(self.number(4))
            if wire_type[0] == "=" and count == 1:
                return Node("ByteArray", (bytes(elements.data).hex(),), elements.offset, "Constants")
            values = tuple(elements.packed(wire_type[1:]) for _ in range(count - 1))
            elements.finish()
            return values
        if wire_type[0] == "?":
            return self.packed(wire_type[1:]) if self.flag() else None
        if wire_type == "bool":
            return self.flag()
        if wire_type == "u32":
            return self.compact()
        if wire_type in ("id", "u64"):
            return self.number(8)
        if wire_type == "u128":
            mode = self.number(1)
            if mode == 0:
                return self.compact()
            if mode in (1, 2):
                return self.number(mode * 8)
            self.fail("invalid u128 tag")
        if wire_type == "i64":
            negative, distance = self.flag(), self.number(8)
            if distance > (MASK64 >> 1):
                self.fail("invalid i64 magnitude")
            return -1 - distance if negative else distance
        if wire_type == "bytes":
            return bytes(self.take(self.number(4))).hex()
        if wire_type in ENUMS:
            tag = self.number(1)
            variants = ENUMS[wire_type]
            if tag >= len(variants):
                self.fail(f"invalid {wire_type} tag {tag}")
            kind, *types = variants[tag]
        else:
            kind, types = wire_type, STRUCTS[wire_type]
        return Node(kind, tuple(self.packed(field) for field in types), start, wire_type)

    def flag(self):
        value = self.number(1)
        if value > 1:
            self.fail("invalid flag")
        return bool(value)


def checked_payload(reader):
    count = len(reader.data) - reader.position - 8
    if count < 0:
        reader.fail("missing checksum")
    payload = reader.part(count)
    expected = reader.take(8)
    if checksum(payload.data) != expected:
        payload.fail("MIR checksum mismatch")
    return payload


def checksum(payload):
    """Rattle's wire checksum for detecting accidental file damage."""
    def mix(state, word):
        value = state ^ ((word * CHECKSUM_WORD) & MASK64)
        return (((value << 29) | (value >> 35)) * CHECKSUM_STATE) & MASK64

    lanes = [CHECKSUM_STATE] * 4
    aligned = len(payload) - len(payload) % 32
    last = bytes(payload[aligned:]).ljust(32, b"\0")
    for block in struct.iter_unpack("<4Q", payload[:aligned]):
        lanes = [mix(state, word) for state, word in zip(lanes, block)]
    lanes = [mix(state, word) for state, word in zip(lanes, struct.unpack("<4Q", last))]
    state = len(payload)
    for lane in lanes:
        state = mix(state, lane)
    return state.to_bytes(8, "little")


def read_unit(path, source_locations=None, *, expected_sha256=None):
    """Read compiler output, optionally comparing it to a trusted build's digest."""
    data = Path(path).read_bytes()
    if expected_sha256 is not None and sha256(data).hexdigest() != expected_sha256:
        raise ImportError(f"{path}: MIR differs from the expected build artifact")
    return decode_unit(data, str(path), source_locations)


def decode_unit(data, artifact="<bytes>", source_locations=None):
    source_locations = source_locations or {}
    header = f"rattle {COMPILER} mir\n".encode()
    reader = Reader(data, artifact)
    if reader.take(len(header)) != header:
        reader.fail(f"expected production MIR from compiler {COMPILER}")
    versions = checked_payload(reader.part(reader.number(8)))
    if versions.take(2) != b"\0\0":
        versions.fail("expected the empty versions table written by rattle mir")
    versions.finish()
    limits = checked_payload(reader.part(12))
    depth = limits.number(4)
    payload = checked_payload(reader)

    def items(wire_type):
        result = []
        for _ in range(payload.compact()):
            item_id, name = payload.number(8), payload.text()
            packed = payload.part(payload.number(4))
            try:
                value = packed.packed(wire_type)
            except RecursionError:
                packed.fail("packed MIR nesting exceeds importer capacity")
            packed.finish()
            location = Location(artifact, value.offset, source_locations.get(name))
            result.append(Item(item_id, name, value, location, bytes(packed.data)))
        return tuple(result)

    functions = items("Function")
    declarations = items("Declaration")
    foreign = tuple(payload.text() for _ in range(payload.compact()))
    payload.finish()
    return Unit(COMPILER, depth, functions, declarations, foreign)


def encode_unit(unit):
    """Reassemble a decoded crate using the original packed item encodings."""
    def checked(data):
        return data + checksum(memoryview(data))

    def compact(value):
        return bytes([value]) if value < 255 else b"\xff" + value.to_bytes(4, "little")

    def text(value):
        raw = value.encode()
        return compact(len(raw)) + raw

    def items(records):
        chunks = [compact(len(records))]
        for item in records:
            chunks.extend((item.id.to_bytes(8, "little"), text(item.name),
                           len(item.packed).to_bytes(4, "little"), item.packed))
        return b"".join(chunks)

    versions = checked(b"\0\0")
    header = f"rattle {unit.compiler} mir\n".encode()
    limits = checked(unit.type_depth.to_bytes(4, "little"))
    foreign = compact(len(unit.foreign)) + b"".join(map(text, unit.foreign))
    payload = items(unit.functions) + items(unit.declarations) + foreign
    return header + len(versions).to_bytes(8, "little") + versions + limits + checked(payload)


def walk(value):
    """Yield every decoded MIR node in encoding order."""
    pending = [value]
    while pending:
        current = pending.pop()
        if isinstance(current, Node):
            yield current
            pending.extend(reversed(current.fields))
        elif isinstance(current, tuple):
            pending.extend(reversed(current))


def symbol_id(name):
    """Rattle ItemId hash of an ordinary qualified path."""
    value = 0xCBF29CE484222325
    for component in name.split("::"):
        for byte in component.encode() + b"\xff":
            value = ((value ^ byte) * 0x100000001B3) & MASK64
    return value


def link(units, entry):
    """Resolve the statically referenced functions and declarations from a named entry."""
    units = tuple(units)
    if not units or len({(unit.compiler, unit.type_depth) for unit in units}) != 1:
        raise ImportError("linked units must agree on compiler and compilation limits")

    items, names = {}, {}
    for unit in units:
        for item in (*unit.functions, *unit.declarations):
            if item.id in items or item.name in names:
                raise ImportError(f"ambiguous MIR symbol {item.name} ({item.id:#018x})")
            if item.name != f"generated_{item.id:016x}" and symbol_id(item.name) != item.id:
                raise ImportError(f"swapped MIR symbol {item.name} ({item.id:#018x})")
            items[item.id] = item
            names[item.name] = item.id
    if entry not in names:
        raise ImportError(f"missing entry {entry}")
    root = names[entry]
    if items[root].value.wire_type != "Function":
        raise ImportError(f"entry {entry} is not a function")

    functions, declarations, edges = {}, {}, []
    pending = [items[root]]
    while pending:
        owner = pending.pop()
        is_function = owner.value.wire_type == "Function"
        found = functions if is_function else declarations
        if owner.id in found:
            continue
        if is_function and not owner.value.fields[5]:
            raise ImportError(f"{owner.name}: missing executable MIR body")
        found[owner.id] = owner

        def require(target, wire_type, node):
            location = Location(owner.location.artifact, node.offset, owner.location.source)
            item = items.get(target)
            if item is None:
                raise ImportError(
                    f"{location.artifact}:{location.offset}: {owner.name}: missing {wire_type} "
                    f"{target:#018x}"
                )
            kind = item.value.wire_type if item.value.wire_type == "Function" else item.value.kind
            if kind not in wire_type.split("/"):
                raise ImportError(f"{owner.name}: expected {wire_type}, found {kind} {item.name}")
            pending.append(item)
            return item, location

        def callee(target, node):
            item, location = require(target, "Function", node)
            if is_function:
                edges.append(Edge(owner.id, item.id, location))
            return item

        for node in walk(owner.value):
            kind, fields = node.kind, node.fields
            if node.wire_type == "FunctionRef":
                if kind != "Function":
                    raise ImportError(
                        f"{owner.location.artifact}:{node.offset}: {owner.name}: "
                        f"unsupported call target {kind}"
                    )
                target = callee(fields[0], node)
                generic_count = target.value.fields[0].fields[0]
                if len(fields[1]) != generic_count:
                    raise ImportError(f"{owner.name}: generic argument count for {target.name}")
            elif node.wire_type == "Statement" and kind == "Call":
                _, reference, arguments = fields
                if reference.kind == "Function":
                    target, _ = require(reference.fields[0], "Function", node)
                    if len(arguments) != len(target.value.fields[1]):
                        raise ImportError(f"{owner.name}: argument count for {target.name}")
            elif node.wire_type == "Term" and kind in ("Named", "Impl"):
                require(fields[0], "Type" if kind == "Named" else "Impl", node)
            elif node.wire_type == "Method":
                callee(fields[0], node)
            elif node.wire_type == "ImplConstant" and kind == "InStatic":
                require(fields[0], "Static", node)
            elif node.wire_type == "Constant":
                if kind == "Function":
                    callee(fields[0], node)
                elif kind == "Static":
                    require(fields[0], "Static", node)
            elif node.wire_type == "Rvalue":
                if kind == "CFunctionPointer":
                    callee(fields[0], node)
                elif kind in ("StaticPointer", "ThreadLocalPointer"):
                    require(fields[0], kind.removesuffix("Pointer"), node)
    return LinkedTable(root, functions, declarations, tuple(edges))
