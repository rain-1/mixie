#!/usr/bin/env python3
"""Compute and replay the whole-artifact closure of a Mixie optimizer certificate."""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import time

CERTIFICATE = Path(__file__).resolve().parents[2] / "next/certificate/check.py"
CERT = runpy.run_path(str(CERTIFICATE))
TARGETS = CERT["THEOREMS"] + ("Build.Checked.image",)


@dataclass
class Artifact:
    path: Path
    headers: set
    entries: dict
    size: int


class Reader:
    def __init__(self, data):
        if not data.startswith(b"ADR2"):
            raise ValueError("expected an ADR2 directory")
        self.data = data
        self.pos = 4

    def uint(self):
        value = 0
        for shift in range(0, 64, 7):
            byte = self.data[self.pos]
            self.pos += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value
        raise ValueError("invalid directory integer")

    def string(self):
        length = self.uint()
        end = self.pos + length
        if end > len(self.data):
            raise ValueError("truncated directory string")
        result = self.data[self.pos:end].decode()
        self.pos = end
        return result

    def list(self, read):
        return [read() for _ in range(self.uint())]


def read_artifact(path):
    links = set()
    fields = {}
    with path.open("rb") as stream:
        if stream.readline() != b"--@ antt-checked 98\n":
            return None
        for line in stream:
            prefix, key, value = line.rstrip(b"\n").split(b" ", 2)
            if prefix != b"--@":
                raise ValueError(f"{path}: invalid artifact header")
            if key in (b"import", b"saw"):
                links.add(value.split()[0].decode())
            fields[key] = value
            if key == b"body":
                break
        if b"part" in fields:
            raise ValueError(f"{path}: expected whole artifacts")
        reads = (int(fields[b"reads"].split()[2])
                 if fields[b"reads"].startswith(b"complete ") else 0)
        size = os.fstat(stream.fileno()).st_size
        length = int(fields[b"directory"])
        stream.seek(-reads - int(fields[b"shows"]) - length, os.SEEK_END)
        reader = Reader(stream.read(length))

    modules = reader.list(reader.string)
    outside = reader.list(lambda: (modules[reader.uint()], reader.string()))

    def read_entry():
        reader.uint()  # Offset of the entry in the kernel body.
        name = reader.string()
        reader.uint()  # Item kind and, for definitions, declaration position.
        statement = reader.uint()
        local = reader.list(reader.uint)
        external = reader.list(lambda: outside[reader.uint()])
        if statement:
            local.extend(reader.list(reader.uint))
            external.extend(reader.list(lambda: outside[reader.uint()]))
            reader.list(reader.string)
        return name, local, external

    rows = reader.list(read_entry)
    if len(rows) != int(fields[b"items"]) or reader.pos != length:
        raise ValueError(f"{path}: inconsistent directory length or item count")
    module = fields[b"module"].decode()
    names = [(module, name) for name, _, _ in rows]
    entries = {
        name: {names[index] for index in local} | set(outside_items)
        for (_, name), (_, local, outside_items) in zip(names, rows)
    }
    if len(entries) != len(rows):
        raise ValueError(f"{path}: duplicate directory name")
    return module, Artifact(path, links, entries, size)


def closure(graph, roots):
    pending = list(roots)
    seen = set()
    while pending:
        node = pending.pop()
        if node not in seen:
            if node not in graph:
                raise ValueError(f"missing dependency {node!r}")
            pending.extend(graph[node])
            seen.add(node)
    return seen


def plan(cache):
    artifacts = {}
    for path in sorted(cache.rglob("*.oantt")):
        result = read_artifact(path)
        if result is None:
            continue
        module, artifact = result
        if module in artifacts:
            raise ValueError(f"duplicate module {module}")
        artifacts[module] = artifact

    def primitive(name):
        return name.split(".")[0] == "Prim"

    entries = {
        (module, name): {edge for edge in dependencies if not primitive(edge[0])}
        for module, artifact in artifacts.items()
        for name, dependencies in artifact.entries.items()
    }
    roots = [(target.rsplit(".", 1)[0], target) for target in TARGETS]
    required = closure(entries, roots)
    module_graph = {
        module: {dependency for dependency in artifact.headers if not primitive(dependency)}
        | {dep_module for name in artifact.entries for dep_module, _ in entries[module, name]}
        for module, artifact in artifacts.items()
    }
    modules = closure(module_graph, {module for module, _ in roots})

    def stats(selected):
        return {"modules": len(selected),
                "items": sum(len(artifacts[module].entries) for module in selected),
                "bytes": sum(artifacts[module].size for module in selected)}

    manifest = {
        "targets": TARGETS,
        "baseline": stats(artifacts),
        "reduced": stats(modules),
        "target_directory_closure": [
            {"module": module, "item": name,
             "dependencies": sorted(entries[module, name])}
            for module, name in sorted(required)
        ],
        "retained": [str(artifacts[module].path.relative_to(cache)) for module in sorted(modules)],
        "omitted": [
            str(artifacts[module].path.relative_to(cache)) for module in sorted(artifacts.keys() - modules)
        ],
    }
    return manifest, {module: artifacts[module] for module, _ in roots}


def run(cmd):
    start = time.perf_counter()
    output = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, text=True).stdout
    return output, time.perf_counter() - start


def target_hashes(roots):
    result = {}
    for target in TARGETS:
        module, _ = target.rsplit(".", 1)
        if module not in result:
            output, _ = run(["antt", "print", "--json", roots[module].path])
            result[module] = {(row["name"], row["kind"]): row["hash"]
                              for row in json.loads(output)["shows"] if row["kind"] in {"interface", "body"} and "name" in row}
    return {target: {kind: result[target.rsplit(".", 1)[0]][target, kind]
                     for kind in ("interface", "body")} for target in TARGETS}


def request_cold_reads(cache):
    # This advises eviction of these files only. The operating system may retain pages.
    for path in cache.rglob("*.oantt"):
        if path.name.endswith(".decls.oantt"):
            continue
        with path.open("rb") as stream:
            os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)


def replay(cache, kernel, jobs, log):
    command = [
        "antt-core", "--kernel", kernel, "--step-limit", CERT["LIMIT"], "-j", str(jobs),
        "--allow-native-ext", "nat,char,string", "--allow-axioms", "Prim.Axiom.lem,Prim.Axiom.ac",
        "--hashes", *[flag for target in TARGETS for flag in ("--show", target)], cache,
    ]
    output, elapsed = run(command)
    log.write_text(output)
    sections = re.findall(
        r'^-- content hash of the statement of "([^"]+)": ([0-9a-f]+);[^\n]*\n'
        r'(-- it rests on [^\n]+)$', output, re.M
    )
    if {target for target, _, _ in sections} != set(TARGETS) or len(sections) != len(TARGETS):
        raise ValueError(f"{log}: missing target verdict")
    if any(not summary.endswith("; axioms: none") for _, _, summary in sections):
        raise ValueError(f"{log}: target rests on axioms")
    return {"seconds": elapsed, "items": int(re.search(r"^checked: (\d+) items?", output, re.M)[1]),
            "target_results": sorted(sections)}


def validate_replay(record, kernel, run, items):
    """Match logical judgments globally and native-use counts per kernel."""
    if run["items"] != items or run["seconds"] <= 0:
        raise ValueError("incomplete replay")
    judgments, native = {}, {}
    for target, digest, summary in run["target_results"]:
        match = re.fullmatch(
            r"-- it rests on (\d+) other items; items that took an answer from native code: "
            r"(\d+); axioms: none", summary)
        if not match or target in judgments or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"{target}: malformed, repeated or non-axiom-free judgment")
        judgments[target] = {"statement": digest, "dependencies": int(match[1]), "axioms": []}
        native[target] = int(match[2])
    if set(judgments) != set(TARGETS) or record.setdefault("judgments", judgments) != judgments:
        raise ValueError("target replay judgments changed")
    if record.setdefault("native_items", {}).setdefault(kernel, native) != native:
        raise ValueError(f"{kernel}: native use changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="fresh artifact cache of both certificate projects")
    parser.add_argument("output", type=Path, help="new directory for manifests and replay logs")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir()
    manifest, roots = plan(args.cache)
    manifest["target_hashes"] = target_hashes(roots)
    file = args.output / "manifest.json"
    file.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Artifact counts {manifest['baseline']} → {manifest['reduced']}", flush=True)
    if args.plan_only:
        return

    reduced = args.output / "reduced"
    reduced.mkdir()
    for path in manifest["retained"]:
        destination = reduced / path
        destination.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(args.cache / path, destination)
    reduced_roots = {
        module: Artifact(reduced / artifact.path.relative_to(args.cache),
                         artifact.headers, artifact.entries, artifact.size)
        for module, artifact in roots.items()
    }
    if target_hashes(reduced_roots) != manifest["target_hashes"]:
        raise ValueError("target artifact interface or body hash changed")

    expected = {}
    for kernel in ("proved", "new"):
        for variant, cache in (("baseline", args.cache), ("reduced", reduced)):
            for mode in ("cold", "warm"):
                if mode == "cold":
                    request_cold_reads(cache)
                key = f"{kernel}-{variant}-{mode}"
                result = replay(cache, kernel, args.jobs, args.output / f"{key}.log")
                validate_replay(expected, kernel, result, manifest[variant]["items"])
                manifest.setdefault("replays", {})[key] = result
                file.write_text(json.dumps(manifest, indent=2) + "\n")
                print(f"{key} {result['seconds']:.3f}s, {result['items']} items", flush=True)


if __name__ == "__main__":
    main()
