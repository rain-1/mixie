"""Prove agreement for a fresh native specialization of the bootstrap client."""

import json
import os
import re
from pathlib import Path
import struct
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
SPECIALIZE = HERE.parent / "specialize"
sys.path.insert(0, str(SPECIALIZE))
from check import client, runner
from reference import SpecializationRequest


def native_words(directory):
    driver = directory / "driver"
    subprocess.run(["bash", SPECIALIZE / "build.sh", driver], check=True)
    request = SpecializationRequest(client(), ((0, 9),), 100000, 1)
    words = request.to_words()
    report = subprocess.run(
        [driver], input=struct.pack(f"<{len(words)}Q", *words),
        stdout=subprocess.PIPE, check=True, timeout=30,
    )
    status, count, *packet = map(int, report.stdout.split())
    if status or count != len(packet) or runner.decode(packet).request != request:
        raise ValueError("native driver did not return the requested specialization")
    return packet


def replay(directory, packet):
    src = directory / "src"
    src.mkdir()
    project = json.loads((HERE / "antt-project.json").read_text())
    project["mounts"] = {
        name: str((HERE / path).resolve()) for name, path in project["mounts"].items()
    }
    (directory / "antt-project.json").write_text(json.dumps(project))
    observed = src / "Lib.antt"
    literal = ", ".join(map(str, packet))
    observed.write_text(
        (HERE / "src" / "Lib.antt").read_text()
        + "\nabbrev returned : List ℕ\n"
        f"returned = [ {literal} ]\n\n"
        "pub native-packet : returned ≡ packet\n"
        "native-packet = refl\n"
    )
    cache = directory / "cache"
    env = dict(os.environ, ANTT_CACHE_DIR=str(cache))
    subprocess.run(["antt", "check", src], env=env, check=True)
    claims = ("matching", "behavior", "native-packet")
    shows = [value for claim in claims for value in ("--show", f"SolBootstrapCertificate.{claim}")]
    report = subprocess.run(
        ["antt-core", "--kernel", "both", "--allow-native-ext", "nat", *shows, cache],
        env=env, text=True, stdout=subprocess.PIPE, check=True,
    ).stdout
    lines = [line for line in report.splitlines() if line.startswith("-- it rests on ")]
    if len(lines) != len(claims) or not all(line.endswith("; axioms: none") for line in lines):
        raise ValueError(report)
    print(f"PASS {len(packet)} native words and {len(claims)} claims in both kernels, zero axioms")
    return subprocess.run(
        ["antt", "print", "--standalone", observed, "native-packet"],
        env=env, text=True, stdout=subprocess.PIPE, check=True,
    ).stdout


def reject_mutations(directory, core, packet):
    # Standalone output includes the native Nat declaration, built into antt-core.
    core, count = re.subn(r'^data "Prim\.Native\.Nat\.ℕ"[^\n]*\n(?:  [^\n]*\n)+\n', "", core)
    if count != 1:
        raise ValueError("unexpected native Nat declaration in standalone core")
    baseline = directory / "original.core.antt"
    baseline.write_text(core)
    command = ["antt-core", "--allow-native-ext", "nat", "--kernel"]
    subprocess.run([*command, "both", baseline], check=True)

    literals = re.compile(r"\(\\nat (\d+)\)")
    lines = core.splitlines(keepends=True)
    index, = (i for i, line in enumerate(lines)
              if line.startswith('"SolBootstrapCertificate.returned" = '))
    original = lines[index]
    matches = list(literals.finditer(original))
    if [int(match[1]) for match in matches] != packet:
        raise ValueError("standalone proof does not contain the driver's returned words")

    # Change the linked variant's jump and emit operand in the certificate's
    # asserted native output while holding the program and proof fixed.
    for name, offset, old, new in (("jump", 60, 2, 7), ("emit", 76, 2, 0)):
        if packet[offset] != old:
            raise ValueError(f"unexpected original {name} operand")
        start, end = matches[offset].span(1)
        lines[index] = original[:start] + str(new) + original[end:]
        mutant = directory / f"{name}.core.antt"
        mutant.write_text("".join(lines))
        for kernel in ("proved", "new"):
            trial = subprocess.run(
                [*command, kernel, mutant], text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
            if trial.returncode != 1 or "native-packet.@unfolding" not in trial.stdout:
                raise ValueError(trial.stdout)
        print(f"PASS both kernels rejected the mutated {name} operand")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="bootstrap-certificate-") as work:
        directory = Path(work)
        packet = native_words(directory)
        reject_mutations(directory, replay(directory, packet), packet)
