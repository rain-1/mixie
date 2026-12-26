"""Programs that reach each memory fault, run by `Machine` for the expectation.

The pinned producer never faults, so these exercise aliasing, one-past and
out-of-range projections, writes to read-only storage, uninitialized reads and
inactive variants on small synthetic functions.
"""
from pathlib import Path
import sys

from project import MIRSEM

sys.path.append(str(MIRSEM))
import differential as base  # noqa: E402
import edges  # noqa: E402
import model  # noqa: E402
from model import machine  # noqa: E402
from edges import U64, USIZE, Body, copy, constant, function, node, rv  # noqa: E402

POINTER = node("NonNull", wire="Ty")


def element(i):
    return node("Element", i, wire="Projection")


def further(i):
    return node("Further", i, wire="Projection")


def field(tag, index):
    return node("Field", tag, index, wire="Projection")


def place(local, *projections):
    return node("Place", copy(local), U64, projections, wire="Place")


def at(n):
    return constant(USIZE, n)


def load(local, *projections):
    """fn(pointer) -> u64 { return load(place) }"""
    b = Body()
    return function([POINTER], U64, [U64], [
        b("Assign", 1, rv("Load", place(local, *projections))), b("Return", copy(1))])


def store_load(store_at, load_at, pointers=1):
    """Store 99 through the first pointer, load through the last."""
    b = Body()
    result = pointers
    return function([POINTER] * pointers, U64, [U64], [
        b("Store", place(0, *store_at), constant(U64, 99)),
        b("Assign", result, rv("Load", place(pointers - 1, *load_at))),
        b("Return", copy(result))])


def address_only(*projections):
    """Compute an element address without touching it."""
    b = Body()
    return function([POINTER], U64, [POINTER, U64], [
        b("Assign", 1, rv("AddressOf", place(0, *projections))),
        b("Assign", 2, rv("Operand", constant(U64, 1))), b("Return", copy(2))])


# Cells: (value, readonly). Arguments name cells by number.
THREE = ((10, 11, 12), False)
FROZEN = ((10, 11, 12), True)
BLANK = (None, False)
VARIANT = (machine.Product(1, (5,)), False)


def programs():
    """(name, function, cells, argument cells)."""
    yield "element-in-range", load(0, element(at(2))), [THREE], [0]
    yield "element-one-past-load", load(0, element(at(3))), [THREE], [0]
    yield "element-outside", load(0, element(at(4))), [THREE], [0]
    yield "one-past-address", address_only(element(at(3))), [THREE], [0]
    yield "past-one-past-address", address_only(element(at(4))), [THREE], [0]
    yield "further-adds", load(0, element(at(1)), further(at(1))), [THREE], [0]
    yield "further-one-past", load(0, element(at(2)), further(at(1))), [THREE], [0]
    yield "store-in-range", store_load((element(at(1)),), (element(at(1)),)), [THREE], [0]
    yield "store-keeps-neighbour", store_load((element(at(1)),), (element(at(2)),)), [THREE], [0]
    yield "store-one-past", store_load((element(at(3)),), (element(at(0)),)), [THREE], [0]
    yield "store-read-only", store_load((element(at(0)),), (element(at(0)),)), [FROZEN], [0]
    yield "store-read-only-one-past", store_load((element(at(3)),), (element(at(0)),)), [FROZEN], [0]
    yield "load-read-only", load(0, element(at(0))), [FROZEN], [0]
    yield "uninitialized-load", load(0), [BLANK], [0]
    yield "uninitialized-element", load(0, element(at(0))), [BLANK], [0]
    yield "uninitialized-store-element", store_load((element(at(0)),), (element(at(0)),)), [BLANK], [0]
    yield "initialize-then-load", store_load((), ()), [BLANK], [0]
    yield "self-alias", store_load((element(at(0)),), (element(at(0)),), 2), [THREE], [0, 0]
    yield "distinct-cells", store_load((element(at(0)),), (element(at(0)),), 2), [THREE, THREE], [0, 1]
    yield "variant-field", load(0, field(1, 0)), [VARIANT], [0]
    yield "inactive-variant-load", load(0, field(0, 0)), [VARIANT], [0]
    yield "variant-field-store", store_load((field(1, 0),), (field(1, 0),)), [VARIANT], [0]
    yield "inactive-variant-store", store_load((field(0, 0),), (field(1, 0),)), [VARIANT], [0]


def cell_text(value, readonly):
    if value is None:
        content = "none"
    elif isinstance(value, machine.Product):
        content = f"(some (v-struct {value.tag} (vcons (v-int k-u64 {value.fields[0]}) vnil)))"
    else:
        items = "".join(f"(vcons (v-int k-u64 {w}) " for w in value)
        content = f"(some (v-array {items}vnil{')' * len(value)}))"
    return f"cell {'true' if readonly else 'false'} {content}"


def run(f, cells, arguments, limit=1000):
    engine = model.fresh_machine(edges.linked({1: f}))
    built = [model.Recorded(value, readonly) for value, readonly in cells]
    log = []
    for key, code in list(engine.code.items()):
        engine.code[key] = model.Traced(key, code, log)
    engine.remaining = limit
    try:
        out, failure = engine.call(1, [machine.Pointer(built[i]) for i in arguments], ()), None
    except machine.Unsupported as error:
        out, failure = None, str(error)
    if failure is not None:
        return model.OUTCOMES[failure], log, failure
    index_of = {id(c): i for i, c in enumerate(model.CELLS)}
    memory = base.listing(["none" if c.value is None else f"some {base.erase(c.value, index_of)}"
                           for c in model.CELLS])
    return f"saw-return {base.erase(out, index_of)} {memory}", log, failure


def fault_modules():
    modules, report = {}, []
    for name, f, cells, arguments in programs():
        outcome, log, failure = run(f, cells, arguments)
        fuel = len(log)
        if run(f, cells, arguments, fuel)[:2] != (outcome, log):
            raise ValueError(f"{name}: the Python budget is not exact")
        if run(f, cells, arguments, fuel - 1)[2] != "execution limit":
            raise ValueError(f"{name}: the Python model needs less fuel than it used")
        table = "table"
        text = (f"\nabbrev functions : List Function\nfunctions = "
                f"{base.listing([edges.function_text(1, f)])}\n\n"
                f"abbrev table : Table\ntable = record {{ records = []; depth = 0; "
                f"functions = functions; declarations = [] }}\n")
        initial = (1, "[]", base.listing([f"v-ptr (ptr {i} none [])" for i in arguments]),
                   f"heap {base.listing([cell_text(*c) for c in cells])} []")
        body, names = base.lemmas(name, initial, outcome, log, fuel, table)
        module = "Fault_" + name.replace("-", "_")
        prelude = edges.PROGRAM_PRELUDE + "from MirSem.Value use vnil, vcons, v-struct, v-array, v-ptr\nfrom MirSem.Reference use ptr, cell\n"
        modules[module] = (base.module_text(body, prelude, table, text), names)
        report.append((name, fuel, outcome.split(" [")[0]))
    return modules, report
