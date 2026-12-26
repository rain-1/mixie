"""Check an archived trials.py run against the reviewed checkout without replaying it."""

import argparse
import json
from pathlib import Path
import re

from trials import GROUPS, KERNELS, LABELS, ROUNDS, order
from prepare_clients import HERE, REUSE, store
from definitions import TABLE
from prepare import PINS, reviewed

MODES = ("stock", "hand", "generated")
WIDTHS = {"Take": 8, "Offsets": 32}
BASE_GENERATORS = ("definitions.py", "block.py", "Take.antt.in", "store.py", "lanes.py")
DERIVE_GENERATORS = ("offsets.py", "parser_batch.py", "prepare_clients.py")
METRICS = ("wall_ns", "cpu_ns", "rss_kib")
# Pin the complete pre-direct-generation archive separately. Fresh runs
# must still use the generator digests from this checkout.
ORIGINAL_MANIFEST = "9f9b2951f24e539f4b3b2c29df8ee9a197be989dc1dbe2ae39ae71af9a71d8c5"
CLIENT_PINS = {
    "table": (91, "8a43fc6d4f0a2a9d286ad5fb57d51f5780c78d1e5a3889da529b0caa4098c52e"),
    "theorem": (97, "e1db649cdf631533c936c55d8f539de58e5e15c995be7541177ce54284383d40"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def object_fields(data, fields, context):
    require(type(data) is dict and data.keys() == set(fields),
            f"{context}: unexpected fields")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def decode(text):
    return json.loads(text, object_pairs_hook=unique_object)


def integer(value, context, minimum=1):
    require(type(value) is int and value >= minimum,
            f"{context}: expected integer >= {minimum}")


def digest(value, context):
    require(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value),
            f"{context}: malformed SHA-256")


def metrics(data, fields, context):
    for field in fields:
        integer(data[field], f"{context}.{field}")


def check_manifest(directory, manifest):
    object_fields(manifest, ("clients", "receipts", "preparation"), "manifest")
    object_fields(manifest["receipts"], MODES, "receipts")
    object_fields(manifest["preparation"], MODES, "preparation")
    metrics(manifest["preparation"], MODES, "preparation")
    object_fields(manifest["clients"], (f"{g}-{m}" for g in GROUPS for m in MODES),
                  "clients")
    require(reviewed(TABLE), "changed original source")
    base = {name: store.digest(REUSE / name) for name in BASE_GENERATORS}
    derive = {name: store.digest(HERE / name) for name in DERIVE_GENERATORS}
    toolchain = None
    archived_generator = False
    for mode in MODES:
        kinds = () if mode == "stock" else WIDTHS
        receipts = manifest["receipts"][mode]
        object_fields(receipts, kinds, f"{mode} receipts")
        for kind in kinds:
            context = f"{mode} {kind}"
            receipt = receipts[kind]
            object_fields(receipt, ("identity", "source", "claims", "object",
                                    "build_ns", "cpu_ns"), context)
            identity = receipt["identity"]
            object_fields(identity, ("kind", "width", "parents", "env"), context)
            parents = ("Bytes", "Checksum") if kind == "Offsets" else ("Bytes",)
            require(identity["parents"] == {p: PINS[p] for p in parents},
                    f"{context}: changed parent source")
            integer(identity["width"], context)
            require(identity["kind"] == kind and identity["width"] == WIDTHS[kind],
                    f"{context}: unexpected specialization")
            env = identity["env"]
            fields = ("tools", "library", "native", "generator")
            object_fields(env, (*fields, "derive") if mode == "generated" else fields,
                          context)
            require(env["generator"] == base, f"{context}: changed base generator")
            if mode == "generated":
                archived_generator |= env["derive"] != derive
            object_fields(env["tools"], ("antt", "antt-core"), context)
            for value in (*env["tools"].values(), env["library"]):
                digest(value, context)
            require(env["native"] == ["nat"], f"{context}: unexpected native extensions")
            current = (env["tools"], env["library"])
            if toolchain is None:
                toolchain = current
            require(toolchain == current, f"{context}: inconsistent toolchain")
            for field in ("source", "object"):
                digest(receipt[field], context)
            if mode == "generated":
                module = directory / f"Fast{kind}.antt"
                require(receipt["source"] == store.digest(module),
                        f"{module.name}: residual source hash mismatch")
            require(receipt["claims"] == [f"InstrTable.Fast{kind}.{law}"
                                          for law in store.CLAIMS[kind]],
                    f"{context}: wrong audited claims")
            metrics(receipt, ("build_ns", "cpu_ns"), context)
        for group in GROUPS:
            name = f"{group}-{mode}"
            client = manifest["clients"][name]
            counts, statements = CLIENT_PINS[group]
            object_fields(client, ("objects", "modules", "elaboration_ns", "reused",
                                   "statements", "client_cpu_ns"), name)
            digest(client["objects"], name)
            metrics(client, ("modules", "elaboration_ns", "client_cpu_ns"), name)
            require(client["modules"] == counts + len(kinds), f"{name}: wrong module count")
            require(client["statements"] == statements, f"{name}: changed signatures")
            require(client["reused"] == sorted(f"InstrTable.Fast{k}.oantt" for k in kinds),
                    f"{name}: unexpected reused modules")

    if archived_generator:
        require(store.key(manifest) == ORIGINAL_MANIFEST, "changed derived generator")


def check_rows(directory, kernel, kernel_index):
    path = directory / f"{kernel}.jsonl"
    rows = path.read_text().splitlines()
    require(len(rows) == ROUNDS * len(GROUPS), f"{path.name}: incomplete round coverage")
    verdicts = {}
    for index in range(ROUNDS):
        step = 1 if (index + kernel_index) % 2 == 0 else -1
        for offset, group in enumerate(GROUPS[::step]):
            position = index * len(GROUPS) + offset
            context = f"{path.name}:{position + 1}"
            row = decode(rows[position])
            object_fields(row, ("index", "kernel", "group", "order", *LABELS), context)
            integer(row["index"], context, minimum=0)
            require((row["index"], row["kernel"], row["group"]) == (index, kernel, group),
                    f"{context}: unexpected round, kernel or group")
            require(row["order"] == order(index), f"{context}: changed replay order")
            for label in LABELS:
                sample = row[label]
                object_fields(sample, (*METRICS, "output"), f"{context} {label}")
                metrics(sample, METRICS, f"{context} {label}")
                output = sample["output"]
                digest(output, f"{context} {label}")
                key = (group, "stock" if label in ("a", "aa") else label)
                require(verdicts.setdefault(key, output) == output,
                        f"{context} {label}: unstable verdict")


def check(directory):
    run = decode((directory / "run.json").read_text())
    object_fields(run, ("rounds", "cpus", "manifest"), "run")
    integer(run["rounds"], "rounds")
    require(run["rounds"] == ROUNDS, "unexpected round count")
    object_fields(run["cpus"], KERNELS, "CPU assignments")
    cpus = [run["cpus"][kernel] for kernel in KERNELS]
    for cpu in cpus:
        integer(cpu, "CPU assignment", minimum=0)
    require(cpus[0] < cpus[1], "expected distinct CPU assignments in ascending order")
    manifest = decode((directory / "manifest.json").read_text())
    require(run["manifest"] == store.key(manifest), "manifest hash mismatch")
    check_manifest(directory, manifest)
    for kernel_index, kernel in enumerate(KERNELS):
        check_rows(directory, kernel, kernel_index)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        check(args.directory)
    except (OSError, ValueError) as error:
        parser.exit(1, f"invalid archive: {error}\n")
    print(f"Archive verified: {ROUNDS} rounds per graph and kernel")
