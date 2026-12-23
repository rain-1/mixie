"""Check observational equivalence of fully bound, forward-only B1 packets."""

import argparse
import base64
import json
import lzma
import os
import re
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path[:0] = [str(BASE / path) for path in ("residual", "freeze")]
from freeze_store import Store
from runner import decode

PROJECT = "SolBootstrapLawFive"
CORE = ["antt-core", "--allow-native-ext", "nat", "--kernel"]
NAMES = tuple(f"{kind}_{index}" for kind in ("acc", "stack") for index in range(3))


def unpack(blob):
    return [word for (word,) in struct.iter_unpack("<Q", blob)]


def frozen(directory):
    if directory is not None:
        if not (directory / "manifest.json").is_file():
            raise ValueError(f"missing freeze manifest in {directory}")
        return Store(directory).get
    with lzma.open(BASE / "futamura" / "stages.json.xz", "rt") as compressed:
        artifacts = json.load(compressed)
    return lambda key: unpack(base64.b64decode(artifacts[key], validate=True))


def lower(prefix, program, bindings):
    """Lift each instruction independently, retaining every PC and fuel tick."""
    lines = [
        f"abbrev {prefix}-binding-{slot} : ℕ\n{prefix}-binding-{slot} = {value}"
        for slot, value in bindings.items()
    ]
    regs = [f"r{i}" for i in range(program.registers)]
    arguments = " ".join(regs)

    for pc in reversed(range(len(program.code))):
        op, *args = program.code[pc]

        def at(target, dst=None, value=None):
            if not pc < target < len(program.code):
                raise ValueError(f"unsupported control edge {pc} → {target}")
            values = [value if index == dst else reg for index, reg in enumerate(regs)]
            return f"({prefix}-{target}" + "".join(f" {value}" for value in values) + ")"

        def continuation(dst):
            return f"(λ value. {at(pc + 1, dst, 'value')})"

        if op in ("static", "const"):
            dst, value = args
            if op == "static":
                value = f"{prefix}-binding-{value}"
            body = f"step {at(pc + 1, dst, str(value))}"
        elif op == "eq":
            dst, left, right = args
            body = f"step {at(pc + 1, dst, f'(equal-word {regs[left]} {regs[right]})')}"
        elif op == "add":
            dst, left, right = args
            body = f"plus {regs[left]} {regs[right]} {continuation(dst)}"
        elif op == "load":
            dst, index = args
            body = f"read {regs[index]} {continuation(dst)}"
        elif op == "emit":
            body = f"emit {regs[args[0]]} {at(pc + 1)}"
        elif op == "branch":
            condition, yes, no = args
            body = f"branch {regs[condition]} {at(yes)} {at(no)}"
        elif op == "jump":
            body = f"step {at(args[0])}"
        elif op == "return":
            body = f"ret {regs[args[0]]}"
        elif op == "refuse":
            body = "refuse"
        else:
            raise ValueError(f"unsupported instruction {op}")
        name = f"{prefix}-{pc}"
        lines.append(f"abbrev {name} : " + "ℕ → " * len(regs) + "Tree")
        lines.append(f"{name} {arguments} = {body}" if regs else f"{name} = {body}")
    return "\n".join(lines)


def module(packet, name):
    if re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", name) is None:
        raise ValueError(f"invalid AnTT proof name {name!r}")
    linked = decode(packet)
    source = linked.request.program
    if linked.static or len(linked.variants) != 1 or any(kind != "word" for kind in source.static):
        raise ValueError("expected one variant with all word slots bound")
    target = linked.variants[0].program
    bindings = dict(linked.request.bindings)
    inputs = [f"x{i}" for i in range(source.inputs)]
    dynamic = " ".join(inputs)
    initial = "".join(f" {value}" for value in inputs + ["0"] * (source.registers - source.inputs))
    context = "(arena : Memory) (rd len wr cap : ℕ) (fuel : std.Nat.ℕ)"
    if inputs:
        context = f"({dynamic} : ℕ) {context}"
    equivalent = f"{name}-matching"
    source_tree = f"({name}-source-0{initial})"
    target_tree = f"({name}-target-0{initial})"
    return "\n".join((
        lower(f"{name}-source", source, bindings),
        lower(f"{name}-target", target, bindings),
        f"pub {equivalent} : {context} →",
        f"    observe fuel {source_tree} arena rd len wr cap 0 empty ≡",
        f"    observe fuel {target_tree} arena rd len wr cap 0 empty",
        f"{equivalent} = λ {dynamic + ' ' if inputs else ''}arena rd len wr cap fuel. refl",
    ))


def setup(directory, modules):
    source_dir = directory / "src"
    source_dir.mkdir()
    rattle_lib = HERE.parents[4] / "rattle" / "antt" / "lib"
    project = {
        "name": PROJECT,
        "mounts": {"native": str(rattle_lib / "native"), "std": str(rattle_lib)},
        "native-extensions": ["nat"],
    }
    (directory / "antt-project.json").write_text(json.dumps(project))
    source = source_dir / "Lib.antt"
    source.write_text((HERE / "Semantics.antt").read_text() + "\n" + "\n\n".join(modules) + "\n")
    cache = directory / "cache"
    env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
    return source, cache, env


def verify(directory, packets):
    """Generate and check claims for a dictionary of names to packets."""
    source, cache, env = setup(directory, (module(packet, name) for name, packet in packets.items()))
    subprocess.run(["antt", "check", source.parent], env=env, check=True)
    shows = [value for name in packets for value in ("--show", f"{PROJECT}.{name}-matching")]
    report = subprocess.run(
        [*CORE, "both", *shows, cache], text=True, stdout=subprocess.PIPE, check=True,
    ).stdout
    audits = [line for line in report.splitlines() if line.startswith("-- it rests on ")]
    if len(audits) != len(packets) or not all(line.endswith("; axioms: none") for line in audits):
        raise ValueError(report)
    return source, cache, env


def reject_mutations(directory, packet):
    source, _, env = setup(directory, [module(packet, "acc-0")])
    core = subprocess.run(
        ["antt", "print", "--standalone", source], env=env, text=True,
        stdout=subprocess.PIPE, check=True,
    ).stdout
    # The standalone printer includes primitives already installed in antt-core.
    builtin = tuple(f'{prefix}"Prim.' for prefix in ("", "symbol ", "data ", "sealed ", "record "))
    core = "\n\n".join(block for block in core.split("\n\n") if not block.startswith(builtin))
    baseline = directory / "baseline.core.antt"
    baseline.write_text(core)
    subprocess.run([*CORE, "both", baseline], check=True)

    mutations = (
        ("wrong-branch", 4, f'"{PROJECT}.acc-0-target-5"', f'"{PROJECT}.acc-0-target-20"'),
        ("wrong-emission", 24, f'"{PROJECT}.emit" r0', f'"{PROJECT}.emit" r1'),
    )
    for name, pc, original, changed in mutations:
        lines = core.splitlines(keepends=True)
        prefix = f'"{PROJECT}.acc-0-target-{pc}" = '
        index, = (i for i, line in enumerate(lines) if line.startswith(prefix))
        if lines[index].count(original) != 1:
            raise ValueError(f"{name} did not match exactly once")
        lines[index] = lines[index].replace(original, changed)
        mutant = directory / f"{name}.core.antt"
        mutant.write_text("".join(lines))
        for kernel in ("proved", "new"):
            trial = subprocess.run(
                [*CORE, kernel, mutant], text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
            if (trial.returncode != 1 or "acc-0-matching.@unfolding" not in trial.stdout
                    or "TypeMismatch" not in trial.stdout):
                raise ValueError(trial.stdout)
        print(f"PASS both kernels rejected {name} at the observation equality")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, help="sealed Futamura replay directory")
    args = parser.parse_args()
    get = frozen(args.directory)
    packets = {}
    for key in NAMES:
        direct, second, third = (get(f"{key}_{stage}") for stage in ("first", "second", "third"))
        if direct != second or direct != third:
            raise ValueError(f"stage target mismatch for {key}")
        request = decode(third).request
        family, _ = key.split("_")
        if (request.program.to_words() != get(family) or
                request.bindings != tuple(enumerate(get(f"{key}_program")))):
            raise ValueError(f"interpreter or operand mismatch for {key}")
        packets[key.replace("_", "-")] = third
    with tempfile.TemporaryDirectory(prefix="bootstrap-law5-") as work:
        verify(Path(work), packets)
        print(f"PASS {len(packets)} emitted B1 equivalences in both kernels, zero axioms", flush=True)
        mutation = Path(work) / "mutation"
        mutation.mkdir()
        reject_mutations(mutation, packets["acc-0"])


if __name__ == "__main__":
    main()
