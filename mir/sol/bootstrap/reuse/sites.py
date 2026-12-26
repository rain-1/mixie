"""Small, explicit, reviewable link sites in original proof clients."""
from definitions import require
import re

SITES = {
    "Offsets": {
        "Unit": ("full-blocks", [("wire-checksum body", "full-blocks body"),
                                  ("checksum as wire-checksum, ", "")]),
    },
    "Take": {
        "Unit": ("batch, packed-region", [
            ("region size", "packed-region size"),
            ("andthen (take ", "andthen (batch "),
            (", region, take, ", ", "),
        ]),
        "Wire": ("packed-region", [("region size", "packed-region size"), (", region, ", ", ")]),
    },
    "Join": {
        "Wire": ("join", [("ok (x ++ y)", "ok (join x y)")]),
        "Unit": ("join", [("body ++ wire-checksum body", "join body (wire-checksum body)"),
                          ("functions ++ declarations ++ to-compact 0",
                           "join functions (join declarations (to-compact 0))")]),
        "Image": ("join", [("++ words-bytes t.records ++ payload ++ zero-bytes ((8 - size % 8) % 8)",
                             "++ join (words-bytes t.records) (join payload (zero-bytes ((8 - size % 8) % 8)))")]),
    },
    "Front": {
        "Unit": ("skip, prefix", [("drop-front ", "skip "), ("take-front ", "prefix ")]),
        "Image": ("skip, prefix", [("drop-front ", "skip "), ("take-front ", "prefix ")]),
    },
    "Size": {name: ("countFast", []) for name in ("Unit","Wire","Image","Checksum")},
}


def edit(name, text, kinds):
    imports = []
    for kind in kinds:
        if name not in SITES[kind]:
            continue
        symbols, changes = SITES[kind][name]
        imports.append(f"from InstrTable.Fast{kind} use {symbols}")
        if kind == "Size":
            text = re.sub(r"(?<![\w-])length (?=[a-z])", "countFast ", text)
        for old, new in changes:
            require(old in text, f"missing {name} site {old}")
            text = text.replace(old, new)
    return "".join(i+"\n" for i in imports) + text
