"""Check the substitution for the actual parser and encoder bodies as open terms."""
from textwrap import indent

from definitions import HERE, TABLE, project, command, require
from prepare import reviewed
from store import audit, install


def source(table):
    require(reviewed(TABLE), "changed codec")
    wire = (TABLE/"src/Wire.antt").read_text()
    unit = (TABLE/"src/Unit.antt").read_text()
    wire = wire[wire.index("abbrev pub repeat :"):wire.index("abbrev pub bytes-out :")]
    unit = unit[unit.index("abbrev pub expect :"):]
    # Compare the operator substitution against the bodies that were timed.
    fast_wire = (table/"src/Wire.antt").read_text()
    fast_unit = (table/"src/Unit.antt").read_text()
    require(fast_wire[fast_wire.index("abbrev pub repeat :"):fast_wire.index("abbrev pub bytes-out :")]
            == wire.replace("region size", "packed-region size"), "wire body drift")
    require(fast_unit[fast_unit.index("abbrev pub expect :"):] ==
            unit.replace("(take ", "(batch ").replace("region size", "packed-region size")
                .replace("wire-checksum body", "full-blocks body"), "unit body drift")
    template = (HERE/"Codec.antt.in").read_text()
    return template.replace("@wire", indent(wire, "    ")).replace("@unit", indent(unit, "    "))


def check(root, table, entries, env):
    project(root, "Codec", table)
    (root/"src/Lib.antt").write_text(source(table))
    install(entries, root, env)
    command("antt", "check", "-j", "1", root/"src", cache=root/"cache")
    audit(root/"cache", ["Codec.decode-law", "Codec.encode-law"], root/"audit.log")
    print("PASS open decoder and encoder laws in both kernels", flush=True)
