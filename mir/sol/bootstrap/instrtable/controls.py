#!/usr/bin/env python3
"""Negative controls for the pinned-image boundary. Every one runs real AnTT.

Image controls: each mutant is bound by two modules.
  reason  `bind-image mutant ≡ error R` must be accepted by `antt` and replayed
          by `antt-core --kernel both` with no axioms.
  claim   `bind-image mutant ≡ ok producer-table` must be refused by `antt`.
Witness controls edit a generated literal or theorem and require the named
declaration to be refused.

    python3 -B controls.py [--json FILE]
"""
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import tempfile

from common import HERE, antt, antt_core, audited, copy_project
import witness
from witness import importer

PINNED = witness.pinned_bytes()
HEADER, RECORDS, PAYLOAD = witness.split(PINNED)
UNIT = importer.decode_unit(PAYLOAD)
FUNCTIONS = {f.name: f for f in UNIT.functions}
DECLARATIONS = {d.name: d for d in UNIT.declarations}
BODY = 58  # header 28, versions section 18, limits section 12


def need(condition):
    if not condition:
        raise ValueError("control construction no longer matches the pinned image")


def compact(value):
    return bytes([value]) if value < 255 else b"\xff" + value.to_bytes(4, "little")


def image(payload=PAYLOAD, records=RECORDS, header=None, padding=None):
    words = list(header or HEADER)
    words[5] = len(payload)
    words += records
    pad = bytes(-len(payload) % 8) if padding is None else padding
    return struct.pack(f"<{len(words)}Q", *words) + payload + pad


def word_patch(index, value):
    words = list(HEADER)
    words[index] = value
    return struct.pack("<6Q", *words) + PINNED[48:]


def reseal(payload):
    """Recompute the body checksum, so only the edit itself is at fault."""
    return payload[:-8] + importer.checksum(memoryview(payload[BODY:-8]))


def edit(offset, old, new, sealed=True):
    need(PAYLOAD[offset:offset + len(old)] == old)
    changed = PAYLOAD[:offset] + new + PAYLOAD[offset + len(old):]
    return reseal(changed) if sealed else changed


def items():
    """(start, id, name, packed start, end) of every item in the body."""
    at = BODY
    out = []
    for _ in range(2):
        count = PAYLOAD[at]
        need(count < 255)
        at += 1
        for _ in range(count):
            start, ident = at, int.from_bytes(PAYLOAD[at:at + 8], "little")
            size = PAYLOAD[at + 8]
            need(size < 255)
            name = PAYLOAD[at + 9:at + 9 + size].decode()
            packed = at + 9 + size + 4
            end = packed + int.from_bytes(PAYLOAD[packed - 4:packed], "little")
            out.append((start, ident, name, packed, end))
            at = end
    return out


ITEMS = {row[2]: row for row in items()}


def ident(name):
    return ITEMS[name][1].to_bytes(8, "little")


def node_at(offset, kind, wire):
    found = [n for f in UNIT.functions for n in importer.walk(f.value)
             if n.offset == offset and n.kind == kind and n.wire_type == wire]
    need(len(found) == 1)
    return found[0]


def nodes(function, wire, kind=None):
    return [n for n in importer.walk(FUNCTIONS[function].value)
            if n.wire_type == wire and (kind is None or n.kind == kind)]


def exit_depth(depth):
    node = node_at(1671, "Exit", "Statement")
    need(node.fields == (0,))
    return edit(1672, b"\0", compact(depth)) if depth < 255 else None


def callee(offset, old, new):
    node = node_at(offset, "Function", "FunctionRef")
    need(node.fields[0] == ITEMS[old][1])
    return edit(offset + 1, ident(old), ident(new))


def ref_offsets(name):
    target = ITEMS[name][1]
    return [n.offset for f in UNIT.functions for n in importer.walk(f.value)
            if n.wire_type == "FunctionRef" and n.fields[0] == target]


def swap_all_calls(left, right):
    data = bytearray(PAYLOAD)
    for old, new in ((left, right), (right, left)):
        offsets = ref_offsets(old)
        need(offsets)
        for offset in offsets:
            data[offset + 1:offset + 9] = ident(new)
    return reseal(bytes(data))


def set_ids(assignment):
    data = bytearray(PAYLOAD)
    for name, new in assignment.items():
        start = ITEMS[name][0]
        data[start:start + 8] = new
    return reseal(bytes(data))


def rename(name, new_name, new_id):
    start, _, _, packed, _ = ITEMS[name]
    head = new_id + compact(len(new_name)) + new_name.encode() + PAYLOAD[packed - 4:packed]
    return reseal(PAYLOAD[:start] + head + PAYLOAD[packed:])


def record(pc, expected, column, value):
    words = list(RECORDS)
    need(words[4 * pc:4 * pc + 4] == expected)
    words[4 * pc + column] = value
    return image(records=words)


def cond_on_other_local():
    """Point the first Cond of template::compile at its first u64 input."""
    function = FUNCTIONS["template::compile"]
    node = nodes("template::compile", "Statement", "Cond")[0]
    operand = node.fields[0]
    need(operand.kind == "Copy" and operand.fields[0] < 255 and function.value.fields[1][0].kind != "Bool")
    return edit(operand.offset + 1, compact(operand.fields[0]), compact(0))


def drop_last_statement(name):
    """Remove a body's final statement and repair both enclosing lengths."""
    start, _, _, packed, end = ITEMS[name]
    body = FUNCTIONS[name].value.fields[5]
    count, first, last = len(body), body[0].offset, body[-1].offset
    need(1 < count < 254 and body[-1].kind == "Return" and PAYLOAD[first - 5] == count + 1)
    removed = end - last
    length = int.from_bytes(PAYLOAD[first - 4:first], "little")
    need(first + length == end)
    data = (PAYLOAD[:packed - 4] + (end - packed - removed).to_bytes(4, "little")
            + PAYLOAD[packed:first - 5] + bytes([count]) + (length - removed).to_bytes(4, "little")
            + PAYLOAD[first:last] + PAYLOAD[end:])
    return reseal(data)


def image_controls():
    """(id, description, image bytes, expected AnTT reason)."""
    rows = []

    def add(key, text, data, reason):
        rows.append((key, text, data, reason))

    body_end = len(PAYLOAD) - 8
    # truncation, extension and framing
    add("N1a", "payload body one byte short, resealed", image(reseal(PAYLOAD[:body_end - 1] + PAYLOAD[body_end:])), "truncated")
    add("N1b", "payload one byte short, checksum not recomputed", image(PAYLOAD[:body_end - 1] + PAYLOAD[body_end:]), "checksum")
    add("N1c", "one extra byte after the body, resealed", image(reseal(PAYLOAD[:body_end] + b"\0" + PAYLOAD[body_end:])), "trailing")
    add("N2a", "image one word short", PINNED[:-8], "framing")
    add("N2b", "image one byte short", PINNED[:-1], "framing")
    add("N2c", "image one word long", PINNED + bytes(8), "framing")
    add("N2d", "header cut to 47 bytes", PINNED[:47], "framing")
    add("N2e", "empty image", b"", "framing")
    add("N2f", "record count 86", word_patch(1, 86), "framing")
    # identity
    add("N3", "template::compile takes the id of projection::project",
        image(set_ids({"template::compile": ident("projection::project")})), "duplicate-id")
    add("N4", "emitter::emit_linked renamed to template::compile, id unchanged",
        image(rename("emitter::emit_linked", "template::compile", ident("emitter::emit_linked"))), "duplicate-name")
    add("N10", "ids of template::compile and emitter::emit_linked swapped",
        image(set_ids({"template::compile": ident("emitter::emit_linked"),
                       "emitter::emit_linked": ident("template::compile")})), "symbol-id")
    # branch targets
    add("N5a", "Exit depth 0 -> 1 in template::compile (in range)", image(exit_depth(1)), "image-mismatch")
    add("N5b", "Exit depth 0 -> 5 in template::compile (in range)", image(exit_depth(5)), "image-mismatch")
    add("N6", "Exit depth 200 (no such block)", image(exit_depth(200)), "exit-out-of-scope")
    add("N7a", "entry record pc 1 target 2 -> 3", record(1, [3, 6, 2, 17], 2, 3), "record-mismatch")
    add("N7b", "entry record pc 1 target 999", record(1, [3, 6, 2, 17], 2, 999), "record-mismatch")
    # local types and indices
    node_at(218, "Bool", "Ty")
    add("N8a", "Bool local of projection::project -> Usize", image(edit(218, b"\x01", b"\x02")), "local-type")
    result = FUNCTIONS["emitter::charge"]
    need(result.value.fields[2].kind == "Bool")
    add("N8b", "return type of emitter::charge Bool -> Usize",
        image(edit(result.value.fields[2].offset, b"\x01", b"\x02")), "local-type")
    copy = nodes("emitter::rewrite::select", "Operand", "Copy")[0]
    add("B4a", "operand names local 200 of emitter::rewrite::select",
        image(edit(copy.offset + 1, compact(copy.fields[0]), b"\xc8")), "local-index")
    extract = nodes("projection::project", "Rvalue", "Extract")[0]
    need(extract.fields[2] < 2)
    size = len(compact(extract.fields[0].fields[0])) + 1
    field_at = extract.offset + 1 + size + len(compact(extract.fields[1]))
    add("B4b", "Extract names field 9",
        image(edit(field_at, compact(extract.fields[2]), b"\x09")), "field-index")
    add("N8c", "first Cond of template::compile tests a non-Bool local",
        image(cond_on_other_local()), "local-type")
    add("B3", "final Return removed from core::slice::impl-RefSlice-a-T-3::len",
        image(drop_last_statement("core::slice::impl-RefSlice-a-T-3::len")), "bad-target")
    # callees
    add("N9a", "call at 449: projection::bind -> template::compile (same signature)",
        image(callee(449, "projection::bind", "template::compile")), "unreachable-item")
    add("N9b", "call at 821: split_at_mut -> split_at",
        image(callee(821, "core::slice::impl-MutSlice-a-T::split_at_mut",
                     "core::slice::impl-RefSlice-a-T::split_at")), "local-type")
    add("N9c", "call at 1059: RangeTo::index -> Range::index",
        image(callee(1059, "core::slice::index::impl-SliceIndex-a-T-for-RangeTo-usize::index",
                     "core::slice::index::impl-SliceIndex-a-T-for-Range-usize::index")), "local-type")
    add("N9d", "every call of rewrite::select and rewrite::classify exchanged (colliding signatures)",
        image(swap_all_calls("emitter::rewrite::select", "emitter::rewrite::classify")), "image-mismatch")
    missing = ref_offsets("projection::bind")[0]
    add("N9e", "callee id with one bit flipped",
        image(edit(missing + 1, ident("projection::bind")[:1], bytes([ident("projection::bind")[0] ^ 1]))), "missing-item")
    add("N9f", "callee id names a type declaration",
        image(edit(missing + 1, ident("projection::bind"), ident("core::slice::RefSlice"))), "item-kind")
    generics = FUNCTIONS["core::slice::element"].value.fields[0]
    add("N9g", "core::slice::element declares no generic parameter",
        image(edit(generics.offset, b"\x01", b"\x00")), "arity")
    # corrupted bytes and checksums
    add("N11a", "one payload bit flipped, not resealed",
        image(edit(218, b"\x01", b"\x00", sealed=False)), "checksum")
    add("N11b", "image byte equal to 256", None, "byte-range")
    add("N11c", "compiler id in the header changed", image(edit(7, b"1", b"2", sealed=False)), "header")
    # tags and opcodes
    node_at(1671, "Exit", "Statement")
    add("N12a", "statement tag 200", image(edit(1671, b"\x0c", b"\xc8")), "unsupported")
    add("N12b", "statement tag Switch (in the grammar, unused)", image(edit(1671, b"\x0c", b"\x09")), "unsupported")
    need(RECORDS[4:8] == [3, 6, 2, 17])
    first = next(pc for pc in range(len(RECORDS) // 4) if RECORDS[4 * pc] == 1)
    add("N12c", f"entry record pc {first} opcode 1 -> 2",
        record(first, RECORDS[4 * first:4 * first + 4], 0, 2), "record-mismatch")
    add_nodes = [n for f in UNIT.functions for n in importer.walk(f.value)
                 if n.wire_type == "BinaryOp" and n.kind == "Add"]
    add("N12d", "one Add becomes Sub (well typed)",
        image(edit(add_nodes[0].offset, b"\x00", b"\x01")), "image-mismatch")
    # header words and padding
    need(len(PAYLOAD) % 8 == 7)
    add("N13a", "padding byte 01", image(padding=b"\x01"), "padding")
    add("N13b", "version 5", word_patch(0, 5), "version")
    add("N13c", "entry ident flipped", word_patch(4, HEADER[4] ^ 1), "entry")
    add("N13d", "bound flag set", word_patch(2, 1), "bound")
    add("N13e", "fixed policy on an unbound image", word_patch(3, 7), "bound")
    need(PAYLOAD[-1] != 0)
    add("N13f", "payload size one smaller (checksum byte read as padding)", word_patch(5, HEADER[5] - 1), "padding")
    add("N13g", "payload size one larger (padding byte read as checksum)", word_patch(5, HEADER[5] + 1), "checksum")
    # a fully well-formed image that differs only in the limits section
    limits = (129).to_bytes(4, "little")
    add("N14a", "type depth 128 -> 129, limits section resealed",
        image(PAYLOAD[:46] + limits + importer.checksum(memoryview(limits)) + PAYLOAD[58:]), "image-mismatch")
    add("N14b", "type depth 128 -> 129, not resealed", image(edit(46, b"\x80", b"\x81", sealed=False)), "checksum")
    add("N15", "function count written as a long compact integer",
        image(reseal(edit(BODY, b"\x24", b"\xff\x24\0\0\0", sealed=False))), "noncanonical")
    return rows


def literal(data):
    if data is None:  # not a byte string: one element is 256
        return "mutant = 256 ∷ drop-front 1 pinned-image"
    chunks = [str(int.from_bytes(data[i:i + 32], "little")) for i in range(0, len(data), 32)]
    return f"mutant = unchunk {len(data)} {witness.listing(chunks, width=160)}"


def control_module(data, reason, kind):
    imports = ["from InstrTable.Bind use bind-image", "from std.List use List, [], ◌∷◌",
               "from std.Path use refl, ◌≡◌"]
    imports.append("from InstrTable.Pinned use pinned-image" if data is None else
                   "from InstrTable.Pinned use unchunk")
    if data is None:
        imports.append("from InstrTable.Checksum use drop-front")
    imports.append("from Prim.Native.Nat use ℕ")
    if kind == "reason":
        imports.append(f"from InstrTable.Bytes use error, {reason}")
        statement = f"bind-image mutant ≡ error {reason}"
    else:
        imports += ["from InstrTable.Bytes use ok", "from InstrTable.Table use producer-table"]
        statement = "bind-image mutant ≡ ok producer-table"
    return "\n".join(imports) + f"""

abbrev mutant : List ℕ
{literal(data)}

pub {kind} : {statement}
{kind} = refl
"""


def refused(report, path, name):
    """`antt` rejected declaration `name` of `path` as a type mismatch, not for a budget."""
    lines = report.stdout.splitlines()
    mismatch = any(l.startswith(path + ":") and "TypeMismatch" in l for l in lines) \
        and f"in `{name}`" in report.stdout
    return report.returncode != 0 and mismatch and "ResourceLimit" not in report.stdout


class Harness:
    def __init__(self, root):
        self.project = copy_project(root / "project")
        self.cache = root / "cache"
        lib = self.project / "src" / "Lib.antt"
        self.lib = lib.read_text()
        build = antt(self.project, self.cache)
        need(build.returncode == 0)
        lib.write_text(self.lib + "pub mod Control\n")

    def control(self, text):
        (self.project / "src" / "Control.antt").write_text(text)
        return antt(self.project, self.cache)

    def image(self, data, reason):
        accepted = self.control(control_module(data, reason, "reason"))
        if accepted.returncode:
            return False, accepted.stdout, None, None
        replay = antt_core(self.cache, ["InstrTable.Control.reason"])
        claim = self.control(control_module(data, reason, "claim"))
        ok = audited(replay, 1) and refused(claim, "src/Control.antt", "claim")
        return ok, replay.stdout[-2000:] + claim.stdout[-2000:], replay.returncode, claim.returncode

    def positive(self):
        """The same harness must accept the unmodified image, and refuse a wrong reason."""
        good = self.control(control_module(PINNED, None, "claim"))
        need(good.returncode == 0)
        replay = antt_core(self.cache, ["InstrTable.Control.claim"])
        need(audited(replay, 1))
        wrong = self.control(control_module(PINNED, "image-mismatch", "reason"))
        need(refused(wrong, "src/Control.antt", "reason"))


def substitute(path, old, new):
    def apply(source):
        target = source / path
        text = target.read_text()
        match = re.search(old, text)
        need(match is not None)
        target.write_text(text[:match.start()] + match.expand(new) + text[match.end():])
    return apply


def witness_controls():
    """(id, description, edited file, edit, module that must refuse, declaration)."""
    length = "CoreSliceImplRefSliceAT3Len"
    row = str(FUNCTIONS["core::slice::impl-RefSlice-a-T-3::len"].id)
    bind = str(FUNCTIONS["projection::bind"].id)
    compile_id = str(FUNCTIONS["template::compile"].id)
    return [
        ("W1", "table: one goto target off by one", "Fn/TemplateCompile.antt",
         substitute("Fn/TemplateCompile.antt", r"\(goto (\d+)\)", r"(goto 1\1)"), "src/Bind.antt", "decode-pinned"),
        ("W2", "table: one declared local type changed", "Fn/ProjectionProject.antt",
         substitute("Fn/ProjectionProject.antt", r"(locals = \(ns \[ )\(con (\d+)", r"\1(con 1\2"), "src/Bind.antt", "decode-pinned"),
        ("W3", "table: one call instruction retargeted", "Fn/ProjectionProject.antt",
         substitute("Fn/ProjectionProject.antt", rf"(call \d+ ){bind}", rf"\g<1>{compile_id}"), "src/Bind.antt", "decode-pinned"),
        ("W4", "coverage: core helper row (len, pc 0) dropped", "Coverage.antt",
         substitute("Coverage.antt", rf"\({row}, 0, \d+\),\s*", ""), "src/Accounting.antt", "coverage-complete"),
        ("W5", "accounting: 3700 instructions claimed", "Accounting.antt",
         substitute("Accounting.antt", r"3701", "3700"), "src/Accounting.antt", "instruction-count"),
        ("W6", "lookup: projection::project lemma names another function", "Lookup.antt",
         substitute("Lookup.antt", r"(lookup-projection-project : .* ≡ some )fn-projection-project",
                    r"\1fn-template-compile"), "src/Lookup.antt", "lookup-projection-project"),
        ("W7", "table: a declaration layout changed", "Table.antt",
         substitute("Table.antt", r"(value = \(con )(\d+)", r"\g<1>1\2"), "src/Bind.antt", "decode-pinned"),
        ("W8", "table: one entry control record changed", "Table.antt",
         substitute("Table.antt", r"(records = \[ )(\d+)", r"\g<1>1\2"), "src/Bind.antt", "decode-pinned"),
        ("W9", "pinned bytes: one chunk changed", "Pinned.antt",
         substitute("Pinned.antt", r"(pinned-chunks = \[ )(\d)", r"\g<1>1\2"), "src/Bind.antt", "decode-pinned"),
    ]


def main(argv):
    results = []
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        harness = Harness(work / "images")
        harness.positive()
        print("PASS positive control: the pinned image binds; a wrong reason for it is refused")
        for key, text, data, reason in image_controls():
            need(data != PINNED)
            ok, log, replay, claim = harness.image(data, reason)
            digest = hashlib.sha256(data).hexdigest()[:16] if data is not None else "-"
            results.append(dict(id=key, mutation=text, expected=reason, passed=ok, sha256=digest,
                                antt_core_exit=replay, antt_claim_exit=claim))
            print(f"{'PASS' if ok else 'FAIL'} {key:5} error {reason:17} "
                  f"antt-core={replay} claim-exit={claim} sha={digest}  {text}", flush=True)
            if not ok:
                print(log)
        for key, text, path, apply, module, name in witness_controls():
            project = copy_project(work / key)
            apply(project / "src")
            report = antt(project, harness.cache)
            ok = refused(report, module, name)
            results.append(dict(id=key, mutation=text, expected=f"{name} refused", passed=ok,
                                antt_claim_exit=report.returncode))
            print(f"{'PASS' if ok else 'FAIL'} {key:5} {name} refused, antt exit={report.returncode}  {text}", flush=True)
            if not ok:
                print(report.stdout[-3000:])
    passed = sum(r["passed"] for r in results)
    if argv[:1] == ["--json"]:
        Path(argv[1]).write_text(json.dumps(results, indent=1) + "\n")
    print(f"{passed}/{len(results)} negative controls rejected")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
