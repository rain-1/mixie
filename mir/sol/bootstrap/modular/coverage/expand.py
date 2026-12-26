"""Build an explicitly extended MIR codec in scratch and prove four round trips."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

from diagnose import HERE, NAMES, inputs, negative, schema
from clients import library
import codec
from definitions import BASE, TABLE, project, command, require
from prepare import objects, signatures
from store import CLAIMS, audit, digest, key

EXTRA = {"Rvalue": "VariantOf", "Statement": "Switch Unreachable", "IntTy": "U128"}
GENERATED = BASE / "derive/results"


def grammar(*, omit_u128=False):
    require(schema.render() == (TABLE / "src/Schema.antt").read_text(), "unreviewed grammar")
    tags = dict(schema.SUPPORTED)
    for name, additions in EXTRA.items():
        if not (omit_u128 and name == "IntTy"):
            tags[name] += " " + additions
    with patch.object(schema, "SUPPORTED", tags), \
         patch.object(schema, "USED_STRUCTS", [*schema.USED_STRUCTS, "Arm"]):
        return schema.render().replace("restricted to the tags the pinned producer uses.",
                                       "including the five RIV-219 additions.")


def table_for(root, generated=False, *, omit_u128=False):
    table = library(root, GENERATED if generated else None)
    (table / "src/Schema.antt").write_text(grammar(omit_u128=omit_u128))
    return table


def client(root, source, generated):
    table = table_for(root / "table", generated)
    proof = root / "proof"
    project(proof, "RoundTrips", table)
    (proof / "src/Lib.antt").write_text(source)
    cache = proof / "cache"
    command("antt", "check", "-j", "1", proof / "src", cache=cache)
    laws = ([f"InstrTable.Fast{kind}.{law}" for kind in ("Take", "Offsets")
             for law in CLAIMS[kind]] if generated else [])
    audit(cache, NAMES + laws, proof / "audit.log")
    require(not (cache / "InstrTable.Bind.oantt").exists(), "unexpected pinned proof")
    return dict(schema=digest(table / "src/Schema.antt"), modules=len(objects(cache)),
                statements=key(signatures(proof / "audit.log", NAMES)), laws=laws)


def checked_inputs(work):
    source, record = inputs(work)
    prior = json.loads((HERE / "diagnosis.json").read_text())
    for name in ("statements", "negative"):
        prior.pop(name)
    for row in prior["units"].values():
        row.pop("stock")
    require(record == prior, "different diagnosis inputs")
    generated = {p.stem[4:]: digest(p) for p in GENERATED.glob("Fast*.antt")}
    pins = json.loads((HERE.parent / "fresh/results.json").read_text())
    require(generated == pins["module_sources"], "changed generated sources")
    return source, dict(diagnosis=digest(HERE / "diagnosis.json"), generated=generated)


def run(work):
    source, record = checked_inputs(work)
    reference = client(work / "reference", source, False)
    staged = client(work / "staged", source, True)
    require(staged["schema"] == reference["schema"] and
            staged["statements"] == reference["statements"] and
            staged["modules"] == reference["modules"] + 2, "changed public obligations or graph")
    table = work / "staged/table"
    codec.check(work / "codec", table, [], None)
    record.update(reference=reference, staged=staged, open_laws=["Codec.decode-law", "Codec.encode-law"])
    wrong = source.replace("≡ ok inventory", "≡ ok []")
    require(wrong != source, "missing mutation")
    record["false_result"] = negative(work / "false", table, wrong, "inventory")
    reduced = table_for(work / "reduced", omit_u128=True)
    record["missing_tag"] = negative(work / "omitted", reduced, source, "frog")
    require(schema.render() == (TABLE / "src/Schema.antt").read_text(), "changed pinned grammar")
    (work / "expanded.json").write_text(json.dumps(record, indent=2) + "\n")
    print("PASS reference and generated round trips, generated laws, both controls")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
