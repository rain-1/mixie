"""The Python side of the differential: the repository's own `Machine`, run on
the pinned producer table, instrumented without changing what it computes.

Nothing here is trusted. The kernel has to reproduce every trace, result and
final memory that this module records.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path[:0] = [str(BASE / name) for name in ("instrtable", "linked", "lowering", "selfapply")]

import importer  # noqa: E402
import machine  # noqa: E402
import witness  # noqa: E402
from graph import decode_unit  # noqa: E402

CELLS = []


class Recorded(machine.Cell):
    """`machine.Cell`, remembering allocation order."""

    def __init__(self, value=None, readonly=False):
        super().__init__(value, readonly)
        CELLS.append(self)


class Traced(list):
    def __init__(self, ident, code, log):
        super().__init__(code)
        self.ident, self.log = ident, log

    def __getitem__(self, pc):
        self.log.append((self.ident, pc))
        return super().__getitem__(pc)


_, _, PAYLOAD = witness.split(witness.pinned_bytes())
UNIT = decode_unit(PAYLOAD)
TABLE = importer.link([UNIT], UNIT.functions[0].name)
BY_NAME = {item.name: ident for ident, item in TABLE.functions.items()}


def fresh_machine(table=TABLE):
    CELLS.clear()
    machine.Cell = Recorded
    return machine.Machine(table)


OUTCOMES = {
    "execution limit": "saw-exhaustion",
    "strict arithmetic overflow": "saw-trap overflow",
    "signed counter range": "signed",
    "uninitialized register": "saw-refusal uninitialized-local",
    "uninitialized storage": "saw-refusal (memory-fault 1)",
    "one-past load": "saw-refusal (memory-fault 2)",
    "write to static": "saw-refusal (memory-fault 3)",
    "pointer outside allocation": "saw-refusal (memory-fault 4)",
    "inactive field": "saw-refusal (memory-fault 5)",
}
