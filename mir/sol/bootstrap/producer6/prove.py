"""Replay Rattle source theorems and match their bodies to the linked producer."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "linked"))
from importer import Node, read_unit

sys.path.insert(0, str(HERE.parents[1] / "nonadjacent-source"))
support = runpy.run_path(str(HERE.parents[1] / "nonadjacent-source/prove.py"))
paths = support["paths"]
compiler = Path(os.environ.get("RATTLE_BIN", ROOT / ".tools/rattle")).resolve()


def structure(value):
    """Retain wire type, node kind and all fields, ignoring only byte offsets."""
    if isinstance(value, Node):
        return value.wire_type, value.kind, structure(value.fields)
    if isinstance(value, tuple):
        return tuple(map(structure, value))
    return value


def match(work, crate, source, production, prefix, names):
    subprocess.run([compiler, "mir", "--crate-name", crate, "--library-crates", "core",
                    "--interface", work / "core.rti", "--output", work / f"{crate}.mir", source],
                   check=True)
    standalone = read_unit(work / f"{crate}.mir")
    unit = read_unit(ROOT / f"out/sw4/{production}.mir")
    for name in names:
        original, = [f for f in standalone.functions if f.name == f"{crate}::{name}"]
        linked, = [f for f in unit.functions if f.name == prefix + name]
        if structure(original.value) != structure(linked.value):
            raise ValueError(f"{name} differs in the production module")
        print(f"PASS {prefix}{name} matches production MIR", flush=True)


def prove(work, logic, crate, source, names, invariant=False):
    base = ["--crate-name", crate, "--library-crates", "core", "--threads", "3",
            "--contracts", work / "core.contracts", *logic]
    common = [*base, "--interface", work / "core.rti", "--codegen-interface", work / "core.rtc"]
    contracts = work / f"{crate}.contracts"
    subprocess.run([compiler, "contracts", *common, "--output", contracts,
                    "--antt", f"Lib.antt={HERE}/specs/Lib.antt", "--untracked", source], check=True)
    theorem = [compiler, "theorem", *common, "--contracts", contracts,
               "--antt", f"Lib.antt={HERE}/proofs/Lib.antt"]
    if invariant:
        theorem.extend(["--antt", f"Invariants.antt={HERE}/proofs/Invariants.antt"])
    subprocess.run([*theorem, "--output", work / f"{crate}.theorem", "--untracked", source], check=True)
    subprocess.run([compiler, "typing", *base, "--output", work / f"{crate}.typed",
                    work / f"{crate}.theorem"], check=True)
    claims = [f"Rattle-{crate}-{part}" for name in names for part in
              (f"crate-theorems.{name}", f"crate-src.{name}", f"contracts.{name}-ensures-as-written")]
    if invariant:
        claims.append(f"Rattle-{crate}-contracts.merge-requires-as-written")
    stages = ("core.contracts", f"{crate}.contracts", f"{crate}.theorem", f"{crate}.typed")
    paths["replay"]([work / f"{stage}.cache" for stage in stages], claims,
                    work / f"{crate}-kernels.txt", stock_axioms=True)
    return theorem


def annotate_merge(work):
    # The unannotated crate also contains callers whose proofs are open.
    # Isolate this routine, add its domain and measure, then check MIR identity.
    original = (HERE.parent / "bta/analysis.rt").read_text()
    body, sep, _ = original.partition("// Inputs are structurally validated")
    if not sep or body.count("fn merge(") != 1 or body.count("-> bool {") != 1:
        raise ValueError("unexpected merge routine")
    source = work / "merge.rt"
    source.write_text(body.replace("fn merge(", "#[total]\npub fn merge(").replace("-> bool {", """-> bool
    requires {
        (regs ≤ 65536) ×
        (((1 + 2 * regs) * target) + 2 * regs < length facts.old) ×
        (((1 + 2 * regs) * pc) + 2 * regs < length facts.old)
    }
    ensures { length facts.new ≡ length facts.old }
{"""))
    return source


def check_links():
    sys.path.insert(0, str(HERE.parent / "selfapply"))
    from graph import Graph, unpack

    machine = Graph(unpack((ROOT / "out/sw4/s.bin").read_bytes())).machine
    for caller, callees in (
        ("emitter::emit_linked", ("emitter::rewrite::select", "emitter::rewrite::classify")),
        ("analysis::analyze", ("analysis::merge",)),
    ):
        module = read_unit(ROOT / "out/sw4" / (caller.split("::")[0] + ".mir"))
        ids = {}
        for name in (caller, *callees):
            original, = [f for f in module.functions if f.name == name]
            (key, packed), = [(k, f) for k, f in machine.table.functions.items() if f.name == name]
            if structure(original.value) != structure(packed.value):
                raise ValueError(f"{name} changed during linking")
            ids[name] = key
        targets = {ins[2].fields[0] for ins in machine.code[ids[caller]]
                   if ins[0] == "Call" and ins[2].kind == "Function"}
        for callee in callees:
            if ids[callee] not in targets:
                raise ValueError(f"{caller} has no call to {callee}")
            print(f"PASS packaged {caller} calls {callee}", flush=True)


def trial_analysis(work):
    """Report open obligations directly. Propagate Rattle's failure to the caller."""
    source = HERE.parent / "bta/analysis.rt"
    base = ["--crate-name", "analysis", "--library-crates", "core", "--threads", "3",
            "--contracts", work / "core.contracts", *paths["logic_flags"](work),
            "--interface", work / "core.rti", "--codegen-interface", work / "core.rtc"]
    contracts = work / "analysis.contracts"
    subprocess.run([compiler, "contracts", *base, "--output", contracts,
                    "--antt", f"Lib.antt={HERE}/specs/Lib.antt", "--untracked", source], check=True)
    return subprocess.run([compiler, "theorem", *base, "--contracts", contracts, "--trial",
                           "--output", work / "analysis.theorem", "--antt",
                           f"Lib.antt={HERE}/proofs/Lib.antt", "--untracked", source]).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial-analysis", type=Path, metavar="WORK",
                        help="try the complete unannotated analyzer using an existing core build")
    args = parser.parse_args()
    paths["check_pin"]()
    if args.trial_analysis:
        sys.exit(trial_analysis(args.trial_analysis.resolve()))
    check_links()
    output = ROOT / "out/sw6"
    output.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="rewrite-", dir=output))
    print(work, flush=True)
    logic = paths["logic_flags"](work)
    support["build_core"](work, compiler, logic)
    source = HERE.parent / "emitter/rewrite.rt"
    names = ("select", "classify")
    theorem = prove(work, logic, "rewrite", source, names)
    match(work, "rewrite", source, "emitter", "emitter::rewrite::", names)
    bad = work / "bad.rt"
    bad.write_text(source.read_text().replace("if value != 0", "if value == 0"))
    trial = subprocess.run([*theorem, "--output", work / "bad.theorem", "--trial", "--untracked", bad],
                           text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (work / "negative.log").write_text(trial.stdout)
    if trial.returncode != 1 or "select-returns" not in trial.stdout:
        raise RuntimeError(f"expected a failed branch selection obligation, see {work}/negative.log")
    print("PASS wrong branch rejected by Rattle", flush=True)
    source = annotate_merge(work)
    prove(work, logic, "mergeproof", source, ("merge",), invariant=True)
    match(work, "mergeproof", source, "analysis", "analysis::", ("merge",))


if __name__ == "__main__":
    main()
