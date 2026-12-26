"""Check the exact Theorem 8 interfaces, their proof, and audit controls."""

import argparse
import base64
import hashlib
import json
import lzma
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BOOTSTRAP = HERE.parent
sys.path.insert(0, str(BOOTSTRAP / "checked5"))
from specialize import CORE, IMPORTS, PROJECT, definitions, setup

REVIEWED = "c42132c"
S_SHA256 = "b123d384fbe714d82b7e675e69585b4f89b07356185c8312b596b3a115d6b560"
CLAIMS = (
    "trace-stability", "trace-contains-inputs", "theorem-eight", "audit-theorem", "audit-packet",
    "audit-observations", "audit-premises", "audit-exit", "audit-publication", "audit-raw",
    "audit-initial", "audit-model", "audit-rows", "audit-iteration", "audit-self-cycle", "audit-back-edge",
    "audit-fallthrough-range",
)


def linked_graph():
    with lzma.open(BOOTSTRAP / "futamura" / "stages.json.xz", "rt") as archive:
        blob = base64.b64decode(json.load(archive)["s"], validate=True)
    if hashlib.sha256(blob).hexdigest() != S_SHA256:
        raise ValueError(f"packed S differs from reviewed revision {REVIEWED}")
    return [word for (word,) in struct.iter_unpack("<Q", blob)]


def graph_module(graph):
    parts = []
    for i in range(0, len(graph), 64):
        name = f"linked-chunk-{i // 64}"
        values = ", ".join(map(str, graph[i:i + 64]))
        parts.append(f"abbrev {name} : List ℕ\n{name} = [ {values} ]")
    chunks = " ++ ".join(f"linked-chunk-{i}" for i in range(len(parts)))
    parts.append(f"abbrev pub linked-S : List ℕ\nlinked-S = {chunks}")
    return "\n".join(parts)


def check(work, graph, interface, audit, *, bind=False):
    pieces = definitions() + [(BOOTSTRAP / "producer7" / "Simulation.antt").read_text(), graph, interface, audit]
    if bind:
        imports, body = (HERE / "Linked.antt").read_text().split("\n\n", 1)
        pieces.append(body)
    source, cache, env = setup(work, pieces)
    if bind:
        config = work / "antt-project.json"
        project = json.loads(config.read_text())
        project["mounts"]["InstrTable"] = str(BOOTSTRAP / "instrtable")
        config.write_text(json.dumps(project))
    source.write_text(IMPORTS + (imports + "\n" if bind else "") + source.read_text())
    frontend = subprocess.run(["antt", "check", source.parent], env=env, text=True, capture_output=True)
    return frontend, cache


def kernel_audit(cache, claims):
    flags = [value for name in claims for value in ("--show", f"{PROJECT}.{name}")]
    checked = subprocess.run([*CORE, "both", *flags, cache], text=True, capture_output=True)
    if checked.returncode:
        raise ValueError(f"kernel audit exited with {checked.returncode}\n{checked.stderr}\n{checked.stdout[-5000:]}")
    lines = [line for line in checked.stdout.splitlines() if line.startswith("-- it rests on ")]
    if len(lines) != len(claims) or not all(line.endswith("; axioms: none") for line in lines):
        raise ValueError("missing or nonempty kernel audit")
    if len(claims) > 1:
        for name, line in zip(claims, lines):
            print(f"{name} {line.removeprefix('-- it ')}", flush=True)


def require_success(frontend):
    if frontend.returncode:
        raise ValueError(frontend.stdout + frontend.stderr)


def weaken(interface, extra_types, extra_terms):
    header, theorem = interface.split("\npub theorem-eight : ", 1)
    signature, proof = theorem.split("\ntheorem-eight ", 1)
    signature = signature.removesuffix(" → TheoremEight s count out")
    if not signature.endswith("RawSuccess m s buf count out") or " run =" not in proof:
        raise ValueError("control does not match theorem boundary")
    return (
        header + "\npub theorem-eight : " + signature + " →\n    " + extra_types +
        " → TheoremEight s count out\ntheorem-eight " + proof.replace(" run =", f" run {extra_terms} =", 1)
    )


def controls(graph, interface, audit):
    mutants = (
        ("validated output",
         "(candidate : List Op) → Certified (request (source-words s) s.bindings) (output-prefix count out) "
         "s.code s.bindings candidate s.inputs s.registers", "candidate validation-proof"),
        ("equal execution trees",
         "(candidate : List Op) → ((xs : Memory) → tree candidate s.bindings s.inputs xs ≡ "
         "tree s.code s.bindings s.inputs xs)", "candidate tree-agreement"),
        ("solver truth", "(solver-answer : Bool) → solver-answer ≡ true", "solver-answer solver-proof"),
        ("supplied stable trace", "(final : WorkRows) → WorklistTrace s final → "
         "Stable s.code s.bindings final.admits final.dirty", "final supplied-trace supplied-stability"),
    )
    for label, types, terms in mutants:
        mutant = weaken(interface, types, terms)
        with tempfile.TemporaryDirectory() as work:
            frontend, cache = check(Path(work), graph, mutant, "")
            require_success(frontend)
            kernel_audit(cache, ("theorem-eight",))
        with tempfile.TemporaryDirectory() as work:
            frontend, _ = check(Path(work), graph, mutant, audit)
            diagnostic = frontend.stdout + frontend.stderr
            if not frontend.returncode or "in `audit-theorem`" not in diagnostic:
                raise ValueError(f"audit failed to reject the {label} assumption\n{diagnostic}")
        print(f"PASS audit rejects {label} premise", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-controls", action="store_true", help="skip weakened-theorem controls")
    args = parser.parse_args()
    graph = graph_module(linked_graph())
    interface = (HERE / "Interface.antt").read_text()
    audit = (HERE / "Audit.antt").read_text()
    with tempfile.TemporaryDirectory() as work:
        frontend, cache = check(Path(work), graph, interface, audit, bind=True)
        require_success(frontend)
        kernel_audit(cache, CLAIMS + ("linked-words-fit", "linked-image", "linked-table"))
    print(f"PASS theorem and audit in both AnTT kernels, zero axioms, exact S from {REVIEWED}", flush=True)
    if not args.no_controls:
        # Bypass the host digest check and preserve the word count. The
        # byte-level equality must still reject a changed packed graph.
        changed = linked_graph()
        changed[0] ^= 1
        with tempfile.TemporaryDirectory() as work:
            bad, _ = check(Path(work), graph_module(changed), interface, audit, bind=True)
            diagnostic = bad.stdout + bad.stderr
            if bad.returncode != 1 or "in `linked-image`" not in diagnostic or "TypeMismatch" not in diagnostic:
                raise ValueError(f"expected linked-image to reject changed bytes\n{diagnostic[:800]}")
        print("PASS changed linked words rejected at byte equality", flush=True)
        controls(graph, interface, audit)


if __name__ == "__main__":
    main()
