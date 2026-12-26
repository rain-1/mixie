"""Fresh proof projects, a private stock cache and a full dual-kernel audit."""
import argparse
import json
from pathlib import Path

from joint import (HERE, FIRST, NAMES, BASE, IMPORTS, setup, definitions, sha, checked_inputs,
                   objects, key, signatures, audit, command, items, require)
from expand import table_for
from definitions import project


def check_objects(cache, expected):
    found = objects(cache)
    require(len(found) == expected["modules"] and key(found) == expected["objects"],
            "unexpected module set or object content")


def full_audit(work, name, cache, claims, expected):
    check_objects(cache, expected)
    log = work / (name + ".log")
    audit(cache, claims, log)
    require(key(signatures(log, claims)) == expected["statements"] and
            items(log.read_text(), expected["modules"]) == expected["items"],
            "changed obligations")
    check_objects(cache, expected)


def run(work, separate=False):
    work.mkdir(parents=True)
    data = json.loads((HERE / "results.json").read_text())
    graphs = data["graphs"]
    require(data["claims"] == FIRST + NAMES, "unexpected public names")
    prior = json.loads((HERE.parent / "lookup/reads.json").read_text())["producer"]
    producer = work / "producer"
    producer.mkdir()
    text = (BASE / "producer7/Simulation.antt").read_text()
    source, cache, _ = setup(producer, definitions() + [text])
    source.write_text(IMPORTS + source.read_text())
    require(sha(source.read_bytes()) == prior["source"] and FIRST == prior["claims"], "producer drift")

    four, _ = checked_inputs(work / "inputs")
    proof = work / "four"
    project(proof, "RoundTrips", table_for(work / "table"))
    (proof / "src/Lib.antt").write_text(four)
    command("antt", "check", "-j", "1", source.parent, cache=cache)
    if separate:
        full_audit(work, "producer", cache, FIRST, graphs["producer"])
    else:
        check_objects(cache, graphs["producer"])
    second = proof / "cache" if separate else cache
    command("antt", "check", "-j", "1", proof / "src", cache=second)
    if separate:
        full_audit(work, "four", second, NAMES, graphs["four"])
    else:
        full_audit(work, "joint", second, FIRST + NAMES, graphs["joint"])
    print("PASS 14 original obligations and exact object identities in both stock kernels")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--separate", action="store_true")
    args = parser.parse_args()
    run(args.work.resolve(), args.separate)
