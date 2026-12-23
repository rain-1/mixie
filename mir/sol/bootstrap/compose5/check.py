"""Replay a sealed Futamura run and check its concrete projection equations."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path[:0] = [str(BASE / path) for path in ("checked5", "futamura", "law5")]
from specialize import claim, code, literal
from law5.check import CORE, PROJECT, setup
from run import Store, apply, check_closure, native, target_checks, Program

IMPORTS = """from native.List use length, get_or
from std.List use List, [], ◌∷◌, ◌++◌
from std.Path use ap, sym, ◌∙◌
from std.Bool use Bool, ◌&&◌
"""


COMPILED = """
pub data Compiled : Type 0 where
    compiled : List ℕ → List ℕ → List Op → Compiled

abbrev compiled-code : Compiled → List Op
compiled-code (compiled compiler bytes instructions) = instructions
"""


class Module:
    def __init__(self):
        self.parts = [(BASE / "checked5" / "Packet.antt").read_text(), COMPILED]
        self.chunks = {}
        self.audit = []

    def words(self, name, words):
        # Share identical chunks without using hashes or dropping any words.
        chunks = []
        for offset in range(0, len(words), 64):
            block = tuple(words[offset:offset + 64])
            if block not in self.chunks:
                chunk = f"words-{len(self.chunks)}"
                self.chunks[block] = chunk
                self.parts.append(f"abbrev {chunk} : List ℕ\n{chunk} = {literal(block)}")
            chunks.append(self.chunks[block])
        body = " ++ ".join(chunks) if chunks else "[]"
        self.parts.append(f"abbrev {name} : List ℕ\n{name} = {body}")

    def proof(self, name, signature, body="refl"):
        self.parts.append(f"pub {name} : {signature}\n{name} = {body}")
        self.audit.append(name)


def replay(module, get):
    def stage(name, recorded, actual):
        module.words(name + "-sealed", recorded)
        module.words(name + "-replayed", actual)
        module.proof(name + "-replay", f"{name}-replayed ≡ {name}-sealed")

    s = get("s")
    generator = get("cogen")
    check_closure(generator, s, s)
    stage("generator", generator, native(s, s))
    for family in ("acc", "stack"):
        interpreter = get(family)
        module.words(family + "-image", interpreter)
        interpreter_program = Program.from_words(interpreter)
        second = get(family + "_second")
        third = get(family + "_third")
        check_closure(second, s, interpreter)
        check_closure(third, s, interpreter)
        direct = family + "-direct-compiler"
        generated = family + "-generated-compiler"
        stage(direct, second, native(s, interpreter))
        stage(generated, third, apply(generator, interpreter))
        compiler_outputs = family + "-compiler-output-agreement"
        module.proof(compiler_outputs, f"{generated}-replayed ≡ {direct}-replayed")
        module.proof(family + "-compiler-agreement", f"{generated}-sealed ≡ {direct}-sealed",
                     f"sym {generated}-replay ∙ {compiler_outputs} ∙ {direct}-replay")

        for index in range(3):
            key = f"{family}_{index}"
            name = key.replace("_", "-")
            program = get(key + "_program")
            module.words(name + "-program", program)
            packets = {suffix: get(key + "_" + suffix) for suffix in ("first", "second", "third")}
            decoded = {
                suffix: target_checks(words, interpreter_program, program)[0]
                for suffix, words in packets.items()
            }
            outputs = dict(first=native(interpreter, program), second=apply(second, program),
                           third=apply(third, program))
            for suffix, words in outputs.items():
                stage(f"{name}-{suffix}", packets[suffix], words)
            project(module, name, family, packets["first"], decoded)


def project(module, name, family, direct_packet, decoded):
    linked = decoded["first"]
    module.parts.append(claim(name, linked.request, direct_packet))
    module.audit += [name + "-forward", name + "-certificate", name + "-law"]
    inputs, registers = linked.request.program.inputs, linked.request.program.registers
    module.proof(name + "-interpreter", f"{family}-image ≡ image (length {name}-args) "
                 f"{inputs} {registers} {name}-source")
    module.proof(name + "-binding", f"{name}-program ≡ {name}-args")
    module.proof(name + "-direct-packet", f"{name}-first-sealed ≡ {name}-packet")
    for suffix in ("second", "third"):
        emitted = decoded[suffix]
        # Include the decoded instruction list alongside the literal packet equation.
        target = f"{name}-{suffix}-code"
        module.parts.append(f"abbrev {target} : List Op\n{target} = {code(emitted.variants[0].program)}")
        direct = family + "-direct-compiler"
        compiler = direct if suffix == "second" else family + "-generated-compiler"
        sealed = f"(compiled {compiler}-sealed {name}-{suffix}-sealed {target})"
        certified = f"(compiled {direct}-sealed {name}-packet {name}-target)"
        compilation = f"{name}-{suffix}-emission"
        module.proof(compilation, f"{name}-{suffix}-replayed ≡ {name}-first-sealed")
        eq = f"{name}-{suffix}-artifact"
        compiler_eq = (f"ap (λ c. compiled c {name}-{suffix}-sealed {target}) "
                       f"{family}-compiler-agreement ∙ " if suffix == "third" else "")
        module.proof(eq, f"{sealed} ≡ {certified}",
                     compiler_eq + f"ap (λ bytes. compiled {direct}-sealed bytes {target}) "
                     f"(sym {name}-{suffix}-replay ∙ {compilation} ∙ {name}-direct-packet) ∙ refl")
        equation = f"{name}-{suffix}-projection"
        prefix = f"observe fuel (tree"
        suffix_args = f"{name}-args {inputs} xs) arena rd len wr cap 0 empty"
        module.proof(equation, "(xs arena : Memory) (rd len wr cap : ℕ) (fuel : std.Nat.ℕ) →\n"
                     f"    {prefix} (compiled-code {sealed}) {suffix_args} ≡\n"
                     f"    {prefix} {name}-source {suffix_args}",
                     f"λ xs arena rd len wr cap fuel.\n"
                     f"    ap (λ artifact. {prefix} (compiled-code artifact) {suffix_args}) {eq} ∙\n"
                     f"    {name}-law xs arena rd len wr cap fuel")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="sealed Futamura run directory")
    args = parser.parse_args()
    if not (args.directory / "manifest.json").is_file():
        raise ValueError(f"missing freeze manifest in {args.directory}")

    module = Module()
    replay(module, Store(args.directory).get)
    module.audit.append("specialization-law")
    with tempfile.TemporaryDirectory(prefix="bootstrap-compose5-") as work:
        source, cache, env = setup(Path(work), module.parts)
        source.write_text(IMPORTS + source.read_text())
        subprocess.run(["antt", "check", source.parent], env=env, check=True)
        flags = [value for claim_name in module.audit for value in ("--show", f"{PROJECT}.{claim_name}")]
        report = subprocess.run([*CORE, "both", *flags, cache], text=True, stdout=subprocess.PIPE,
                                check=True).stdout
        lines = [line for line in report.splitlines() if line.startswith("-- it rests on ")]
        if len(lines) != len(module.audit) or not all(line.endswith("; axioms: none") for line in lines):
            raise ValueError("missing or nonempty kernel audit")
        print(f"PASS {len(lines)} stage, packet, and projection claims in both kernels, zero axioms")


if __name__ == "__main__":
    main()
