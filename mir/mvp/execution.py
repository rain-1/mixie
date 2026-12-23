"""Re-execute generated importer and optimizer tables inside the AnTT kernels."""
import argparse
import ast
import json
import os
import re
import subprocess
import tempfile

from compile import MIR, project
from frontend import need

LIMIT = "400000000000"
ROOT = MIR.parent / "out/stack"
COMMON = """use Mixer.MIRProducer as P
use Mixer.MIRWitness as W
use Mixer.MIRTrial as T
use Mixer.MIRExec as E
use Mixer.MIRInstalled as I
use Mixer.MIRReuse as Reuse
use Mixer.ImportTable as Import
use Mixer.ImportTotal as Total
use Mixer.FrameBudget as B
from Mixer.Arena use num
from Mixer.StageBytes use block
from RattleLanguage.Value use Value
from RattleMemory.Memory use Memory
use Mixer.MIRPush as Push
use Mixer.MIRPrior as Prior
from native.List use length, get_elem?
from std.Option use some
from std.List use ◌∷◌
from std.Path use refl, subst, ◌≡◌
from std.Bool use true, false
"""


def generated(root, name):
    text = (root / name / "src/Lib.antt").read_text()
    return re.sub(r"(?m)^abbrev (source|raw|original|supplied|returned|budget|program) :", r"abbrev pub \1 :", text)


def ready(module, count):
    # Every tuple proves the entry signature, context and prologue conditions.
    abi = "((refl, refl, refl, refl, refl), " * count + "tt" + ")" * count
    slot, code = (6, "Prior") if count == 13 else (1, "Push")
    return f"""
pub abi-{module} : T.Table {module}.output
abi-{module} = {abi}
pub link-{module} : get_elem? {module}.output {slot} ≡ some {code}.code
link-{module} = refl
"""


def importing(name, producer, client):
    return f"""
pub {name} : P.importer {producer}.output 24 {client}.original {client}.supplied
{name} = P.execute {producer}.output (W.initial {client}.wire) (length {client}.wire) 0
    abi-{producer} 24000 24 omega omega {client}.supplied refl
"""


def structural(client):
    return f"""
-- Only the MIR input and admission facts are used to construct this run.
pub structural : P.importer Import.table (Total.depth {client}.original) {client}.original {client}.image
structural = Total.import-all {client}.original {client}.source {client}.recognized
    {client}.accepted {client}.reconstructed omega omega refl
"""


def mixed_depth(source):
    """Propose two caller slots per nested arm or loop, checked by fits-all."""
    tags = ast.literal_eval(re.search(r"^supplied = (.+)$", source, re.M)[1])
    stack = []
    peak = 0
    for tag in tags:
        if tag in (0, 2):
            stack.append(0)
        elif tag == 1:
            left, right = stack.pop(), stack.pop()
            stack[-1] = max(stack[-1], 1 + max(left, right))
        elif tag == 4:
            inner = stack.pop()
            stack[-1] = max(stack[-1], 1 + inner)
        elif tag == 5:
            need(len(stack) == 1, "bad control tree at function boundary")
            peak = max(peak, stack.pop())
    need(not stack, "unterminated function")
    return 2 * peak


def mixed_pipeline(front, engine, client, depth):
    fork, trial = ("raw", "original") if engine == "Raw" else ("optimized", "generated")
    return f"""
pub prediction : Mixed.output {client}.source {client}.budget ≡ {client}.returned
prediction = refl

pub optimize : P.analyzer {engine}.output {depth} {client}.budget {client}.supplied {client}.returned
optimize = subst (P.analyzer {engine}.output {depth} {client}.budget {client}.supplied) prediction
    (Mixed.derived Forks.{fork} Control.{trial} {depth - 4} (omega, omega)
      {client}.source {client}.supplied {client}.fed {client}.accepted refl omega refl {client}.budget omega refl refl)

pub agreement : AI.Checked {client}.budget {client}.supplied {client}.returned
agreement = Law.checked {client}.budget {client}.source {client}.returned
    (subst (Law.Agreement {client}.budget {client}.source) prediction
      (Law.agrees {client}.source {client}.accepted omega refl {client}.budget omega))
    {client}.supplied {client}.fed {client}.accepted {client}.program {client}.decoded

pub checked : P.Pipeline {front}.output {engine}.output {client}.original (Total.depth {client}.original) {depth}
    {client}.budget {client}.supplied {client}.returned
checked = Total.pipeline {engine}.output {client}.original {depth}
    {client}.budget {client}.supplied {client}.returned
    {client}.admitted optimize agreement omega refl omega refl
"""


def pipeline(front, engine, client, method):
    if method is not None:
        module, structural_depth = method
        if module == "Mixed":
            return mixed_pipeline(front, engine, client, structural_depth)
        shape = f"{client}.straight" if module == "Linear" else f"{structural_depth - 4} {client}.forks"
        return f"""
pub checked : P.Pipeline {front}.output {engine}.output {client}.original (Total.depth {client}.original) {structural_depth}
    {client}.budget {client}.supplied {client}.returned
checked = {module}.generated {client}.original {client}.supplied
    (record {{ program = {client}.source; parsed = {client}.recognized; valid = {client}.accepted;
      fed = {client}.fed; exact = {client}.reconstructed }}) {shape}
    omega refl omega refl {client}.budget omega
"""
    return f"""
pub optimize : P.analyzer {engine}.output 24 {client}.budget {client}.supplied {client}.returned
optimize = P.execute {engine}.output (W.initial (0 ∷ {client}.supplied))
    (length {client}.supplied) {client}.budget abi-{engine} 24000 24 omega omega {client}.returned refl

pub checked : P.Pipeline {front}.output {engine}.output {client}.original (Total.depth {client}.original) 24
    {client}.budget {client}.supplied {client}.returned
checked = Total.pipeline {engine}.output {client}.original 24
    {client}.budget {client}.supplied {client}.returned
    {client}.admitted optimize {client}.checked omega refl omega refl
"""


def regressions():
    return """
-- Refusal cannot establish an output, even one that the host supplied.
pub shallow : W.confirms 0 (length Client.wire) 0
    (E.run Importer.output abi-Importer 24000 0 (W.initial Client.wire) 0
        (length Client.wire) 0 omega omega) Client.supplied ≡ false
shallow = refl

pub short : W.confirms 0 (length Client.supplied) Client.budget
    (E.run Analyzer.output abi-Analyzer 1 24 (W.initial (0 ∷ Client.supplied)) 0
        (length Client.supplied) Client.budget omega omega) Client.returned ≡ false
short = refl

pub corrupt : W.confirms 0 (length Client.supplied) Client.budget
    (E.run Analyzer.output abi-Analyzer 24000 24 (W.initial (0 ∷ Client.supplied)) 0
        (length Client.supplied) Client.budget omega omega) (99 ∷ Client.returned) ≡ false
corrupt = refl
"""


def prepare(root, custom, *, bitcount=False, extra_clients=None):
    work = root / "execution"
    work.mkdir(exist_ok=True)
    lib = project(work, "MIR execution")
    config = work / "antt-project.json"
    cfg = json.loads(config.read_text())
    cfg["name"] = "Execution"
    config.write_text(json.dumps(cfg, indent=2))
    modules = []
    claims = []

    def write(name, text):
        (lib.parent / (name + ".antt")).write_text(text)
        modules.append(name)

    tables = {"Seed": "import", "Copy": "rebuilt", "Raw": "analyze",
              "Analyzer": "analyzer", "Importer": "importer",
              "Client": "client" if custom else "relocated"}
    clients = ["Client"]
    if extra_clients:
        tables.update(extra_clients)
        clients.extend(extra_clients)
    if bitcount:
        tables.update(Client="generic", Ones="ones", Zeros="zeros")
        clients.extend(["Ones", "Zeros"])
    if not custom:
        tables.update(Recursive="recursive", Operators="operators", Straight="linear", Nested="nested",
                      Retry="retry", Early="early", MixedClient="mixed")
        clients.extend(["Recursive", "Operators", "Straight", "Nested", "Retry", "Early", "MixedClient"])
    # A dead loop can need Forks with zero extra splits, giving
    # the same caller bound as Linear. Keep the witness kind explicit.
    methods = {}
    for mod, name in tables.items():
        source = generated(root, name)
        if mod in clients and "pub straight : Main.Linear source" in source:
            methods[mod] = ("Linear", 4)
        elif mod in clients:
            match = re.search(r"^pub forks : Tree.tables source (\d+) ≡ true$", source, re.M)
            if match:
                methods[mod] = ("Forks", 4 + int(match[1]))
        if mod in ("Analyzer", "Importer"):
            need(mixed_depth(source) <= 20, "producer outgrew its caller allowance")
            methods[mod] = ("Mixed", 24)
        elif mod in clients and mod not in methods:
            extra = mixed_depth(source)
            if extra <= 250:
                methods[mod] = ("Mixed", 4 + extra)
        write(mod, source)
    if not custom:
        for name in ("Client", "MixedClient", "Retry", "Early", "Operators"):
            need(methods[name][0] == "Mixed", f"{name} lost the mixed traversal proof")
        need(methods.get("Straight") == ("Linear", 4), "linear client lost the structural optimizer proof")
        need(methods.get("Nested") == ("Forks", 10) and methods.get("Recursive") == ("Forks", 6),
             "nested or recursive client lost the structural branch proof")

    def proof(name, actors, client, body, conclusions):
        imports = "".join(f"use Execution.{m} as {m}\n" for m in dict.fromkeys([*actors, client]))
        if name.startswith("Run") and client in methods:
            proof_module, _ = methods[client]
            if proof_module == "Mixed":
                imports += ("use Mixer.MixProgram as Mixed\nuse Execution.Forks as Forks\n"
                            "use Execution.Control as Control\n"
                            "use Mixer.LawProgram as Law\nuse Mixer.AIProgram as AI\n")
            else:
                imports += f"use Execution.{proof_module} as {proof_module}\n"
        signatures = "".join(ready(m, 13 if m in ("Analyzer", "Raw") else 6) for m in actors)
        write(name, imports + COMMON + signatures + body)
        claims.extend(f"Execution.{name}.{thm}" for thm in conclusions)

    proof("Signatures", ["Analyzer"], "Analyzer", "", ["abi-Analyzer"])
    copy = structural("Copy") + """
pub table : Seed.output ≡ Import.table
table = refl
pub original : Copy.original ≡ Seed.output
original = refl
pub rebuilt : Copy.output ≡ Seed.output
rebuilt = refl
""" + importing("bootstrap", "Seed", "Copy") + importing("again", "Copy", "Copy")
    proof("Bootstrap", ["Seed", "Copy"], "Copy", copy, ["table", "original", "rebuilt", "bootstrap", "again", "structural"])
    for client, front, engine in [("Analyzer", "Copy", "Raw"), ("Importer", "Copy", "Analyzer"),
                                  *((c, "Importer", "Analyzer") for c in clients)]:
        body = pipeline(front, engine, client, methods.get(client)) + structural(client)
        if client == "Analyzer":
            body += """
pub self : Analyzer.original ≡ Raw.output
self = refl
"""
        if client == "Importer":
            body += """
pub self : Importer.original ≡ Copy.output
self = refl
"""
        conclusions = ["checked", "structural"]
        if methods.get(client, (None,))[0] == "Mixed":
            conclusions.extend(["prediction", "optimize", "agreement"])
        # Keep independent bounded replays as regressions, without
        # imposing their search bounds on a custom client's importer.
        if not custom:
            body += importing("read", front, client)
            conclusions.append("read")
        if client in clients:
            depth = methods[client][1] if client in methods else 24
            args = (f"{front}.output {engine}.output {client}.raw (Total.depth {client}.original) {depth} {client}.budget "
                    f"{client}.supplied {client}.returned checked {client}.output "
                    f"{client}.mir-result {client}.layout")
            body += f"""
pub installed : (v : Value) (z : Memory) →
    P.Returns {engine}.output (W.initial (0 ∷ {client}.supplied)) (length {client}.supplied)
        {client}.budget v z → I.Restored {args} v z
installed = I.installed {args}
"""
            conclusions.append("installed")
        else:
            body += f"""
pub reuse : (v : Value) (z : Memory) →
    P.Returns {engine}.output (W.initial (0 ∷ {client}.supplied)) (length {client}.supplied)
        {client}.budget v z → Reuse.Reuse {client}.original (P.decode v z)
reuse = Reuse.generated {front}.output {engine}.output {client}.original (Total.depth {client}.original) 24
    {client}.budget {client}.supplied {client}.returned checked {client}.admitted agreement
"""
            conclusions.extend(["self", "reuse"])
        if client == "Importer":
            body += """
-- Transport from the actual optimizer return, not a second invocation
-- or an assumption of equality between old and optimized code.
pub generated : Total.Implements Importer.output
generated =
    let path = B.replay optimize.exact.path in
    let eq : P.decode (num optimize.result) (block optimize.out.bs) ≡ Importer.output =
        rw (P.read Analyzer.output (W.initial (0 ∷ Importer.supplied)) (length Importer.supplied)
           Importer.budget 24 Importer.returned optimize _ _ path) Importer.mir-result in
    Total.transfer Importer.output (subst (Reuse.Reuse Import.table) eq (reuse _ _ path))
"""
            conclusions.append("generated")
        proof("Run" + client, [front, engine], client, body, conclusions)
    proof("Repeat", ["Importer"], "Analyzer", importing("again", "Importer", "Analyzer"), ["again"])
    write("TransferSites", (MIR / "mvp/abstract/TransferSites.antt").read_text())
    claims.extend("Execution.TransferSites." + thm for thm in
                  ("raw-link", "optimized-link", "original", "optimized", "self",
                   "wrap", "chosen", "forgotten", "dead"))
    write("Linear", (MIR / "mvp/abstract/Linear.antt").read_text())
    claims.extend("Execution.Linear." + thm for thm in
                  ("raw", "optimized", "original", "generated", "complete", "replay"))
    write("Forks", (MIR / "mvp/abstract/Forks.antt").read_text())
    claims.extend("Execution.Forks." + thm for thm in ("raw", "optimized", "original", "generated"))
    write("Control", (MIR / "mvp/abstract/Control.antt").read_text())
    claims.extend("Execution.Control." + thm for thm in ("original", "generated"))
    write("Generations", (MIR / "mvp/abstract/Generations.antt").read_text())
    claims.extend("Execution.Generations." + thm for thm in ("initial", "again", "exists", "stable", "client", "mixed", "verified", "installed", "reuse"))
    if not custom:
        write("MixedChecks", (MIR / "mvp/abstract/MixedChecks.antt").read_text())
        claims.extend("Execution.MixedChecks." + thm for thm in ("depth", "charges", "replay", "later", "closed"))
        write("Rollback", (MIR / "mvp/abstract/Rollback.antt").read_text())
        claims.extend("Execution.Rollback." + thm for thm in ("exhausted", "checked", "restored", "counts", "stale"))
        write("FrameLimit", (MIR / "mvp/abstract/FrameLimit.antt").read_text())
        claims.extend("Execution.FrameLimit." + thm for thm in
                      ("last", "too-shallow", "too-deep", "admitted", "size", "fits",
                       "completed", "error", "refused", "impossible"))
        write("Deep", (MIR / "mvp/abstract/Deep.antt").read_text())
        claims.extend("Execution.Deep." + thm for thm in ("total", "too-shallow", "replay"))
        proof("Fallback", ["Analyzer"], "Operators", """
pub zero : P.analyzer Analyzer.output 24 0 Operators.supplied Operators.supplied
zero = P.execute Analyzer.output (W.initial (0 ∷ Operators.supplied))
    (length Operators.supplied) 0 abi-Analyzer 24000 24 omega omega Operators.supplied refl
""", ["zero"])
        proof("Negative", ["Importer", "Analyzer"], "Client", regressions(), ["short", "shallow", "corrupt"])
    if bitcount:
        write("BitDemo", (MIR / "mvp/abstract/BitDemo.antt").read_text())
        claims.extend("Execution.BitDemo." + thm for thm in
                      ("shape", "ones-run", "zeros-run", "ones", "zeros", "specialization"))
        claims.extend(["Mixer.BitCount.run", "Mixer.BitResult.generic", "Mixer.BitResult.from-memory",
                       "Mixer.BitResult.exported", "Execution.Client.exported", "Execution.Ones.exported",
                       "Execution.Zeros.exported"])
    lib.write_text("".join(f"pub mod {m}\n" for m in modules))
    return work, claims


def verify(root, custom=False, *, bitcount=False):
    work, claims = prepare(root, custom, bitcount=bitcount)
    recheck(work, claims, custom)


def recheck(work, claims, custom):
    with tempfile.TemporaryDirectory() as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        print(f"Checking recursive MIR execution in {work}", flush=True)
        surface = subprocess.run(["antt", "check", "--step-limit", LIMIT, "-j", "2", "src"],
                                 cwd=work, env=env, text=True, capture_output=True)
        if surface.returncode:
            raise RuntimeError((surface.stdout + surface.stderr)[:4000])
        names = ["Mixer.MIRProducer.unique", "Mixer.MIRProducer.chain",
                 "Mixer.ImportTotal.arena", "Mixer.ImportTotal.total", "Mixer.ImportTotal.import-all",
                 "Mixer.ImportTotal.decode", "Mixer.ImportTotal.pipeline", "Mixer.ImportTotal.transfer",
                 "Mixer.TransferArg.read", "Mixer.TransferCompare.compare", "Mixer.TransferStep.run",
                 "Mixer.TransferReference.agrees", "Mixer.TransferReference.join",
                 "Mixer.TransferTotal.transfer", "Mixer.TransferTotal.compare",
                 "Mixer.TransferAdmission.admitted", "Mixer.TransferImage.initial",
                 "Mixer.TransferImage.after", "Mixer.TransferImage.reuse",
                 "Mixer.TransferWalk.run", "Mixer.TransferBlock.run", "Mixer.TransferEntry.run",
                 "Mixer.TransferIdentity.table", "Mixer.TransferProgram.agrees",
                 "Mixer.TransferProgram.optimize", "Mixer.TransferProgram.pipeline",
                 "Mixer.ForkSwap.rotate", "Mixer.ForkArms.run", "Mixer.ForkSplit.run",
                 "Mixer.ForkWalk.run", "Mixer.ForkBlock.loop", "Mixer.ForkBegin.run",
                 "Mixer.MIRGenerations.exists", "Mixer.MIRGenerations.stable",
                 "Mixer.ForkIdentity.matches", "Mixer.ForkProgram.agrees",
                 "Mixer.ForkProgram.optimize", "Mixer.ForkProgram.pipeline",
                 "Mixer.FoldHeader.run", "Mixer.FoldFinish.run", "Mixer.FoldArm.run", "Mixer.FoldEntry.run",
                 "Mixer.RewriteChild.walk", "Mixer.RewriteChild.trials", "Mixer.TrialEnd.run",
                 "Mixer.TrialDecision.decide", "Mixer.TrialStep.run", "Mixer.TrialLoop.run",
                 "Mixer.TrialEntry.run", "Mixer.TrialAgreement.agrees",
                 "Mixer.ControlStructural.fold", "Mixer.ControlStructural.repeat",
                 "Mixer.MixImage.append", "Mixer.MixBegin.run", "Mixer.MixLeave.leave",
                 "Mixer.MixDispatch.closed", "Mixer.MixDynamic.run", "Mixer.MixFold.run",
                 "Mixer.MixLoop.run", "Mixer.MixLoop.fits-all", "Mixer.MixChoice.run",
                 "Mixer.MixWalk.walk", "Mixer.MixWalk.run", "Mixer.MixTable.step",
                 "Mixer.MixEntry.run", "Mixer.MixEntry.execute", "Mixer.MixProgram.written",
                 "Mixer.MixProgram.optimize", "Mixer.MixProgram.derived", "Mixer.MixProgram.pipeline",
                 "Mixer.MIRProducer.execute", "Mixer.MIRWitness.machine",
                 "Mixer.MIRReuse.machine", "Mixer.MIRReuse.only",
                 "Mixer.MIRPush.push", "Mixer.MIRPush.full", "Mixer.MIRPrior.prior",
                 "Execution.RunClient.link-Importer", "Execution.RunClient.link-Analyzer", *claims]
        names.extend(["Mixer.LawSplice.compiled", "Mixer.LawFold.finish", "Mixer.LawBranch.decide",
                      "Mixer.LawSearch.agree", "Mixer.LawLoop.loop", "Mixer.LawWalk.walk",
                      "Mixer.LawTable.rewrite", "Mixer.LawProgram.agrees", "Mixer.LawProgram.exact",
                      "Mixer.LawProgram.correct", "Mixer.LawProgram.states", "Mixer.LawProgram.checked",
                      "Mixer.LawPipeline.pipeline", "Mixer.LawPipeline.generated"])
        if not custom:
            names.extend(["Mixer.LawExample.folded", "Mixer.LawExample.strict", "Mixer.LawExample.exact",
                          "Mixer.LawExample.correct"])
        show = [flag for name in names for flag in ("--show", name)]
        command = ["antt-core", "--kernel", "both", "--allow-native-ext", "nat,char,string",
                   "--step-limit", LIMIT, "-j", "2", *show, cache]
        # Stream the printed terms. Require every requested dependency closure.
        clean = []
        with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
            for line in proc.stdout:
                if line.startswith(b"-- it rests on "):
                    clean.append(line.rstrip().endswith(b"; axioms: none"))
                elif line.startswith((b"kernel:", b"checked:", b"passed")):
                    print(line.decode().strip(), flush=True)
            need(proc.wait() == 0, "execution recheck failed")
        need(clean == [True] * len(names), "missing execution theorem or axiom in dependency chain")
    print(f"Both kernels checked {len(names)} execution conclusions without axioms.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--custom", action="store_true")
    args = parser.parse_args()
    verify(ROOT / "custom" if args.custom else ROOT, args.custom)
