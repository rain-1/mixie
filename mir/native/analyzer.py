"""Build the 13-function analyzer and a closed MIR regression via RattleMini."""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from build import LIMIT, check, mutation
from certificate import certificate, partition, transparent_hints
from project import BOOT, MIR, prepare


def build(dest, folder):
    prepare(folder, True)
    src = folder / "src"
    for module, name in (("Analyzer", "analyzer"), ("Client", "relocated")):
        text = (MIR.parent / "out/stack" / name / "src/Lib.antt").read_text()
        text = re.sub(r"(?m)^abbrev (supplied|returned|budget) :", r"abbrev pub \1 :", text)
        (src / (module + ".antt")).write_text(text)
    shutil.copy(MIR / "native/Analyzer.antt", src / "Whole.antt")
    lib = src / "Lib.antt"
    lib.write_text("pub mod Analyzer\npub mod Client\npub mod Whole\n")
    check(folder, "Whole")
    env = dict(os.environ, JOBS="2", BATCH="300", BATCH_BYTES="300000", ANTT="antt")
    subprocess.run(["bash", BOOT / "assemble.sh", "mixie"], cwd=folder, env=env, check=True)
    if (folder / "stubs").read_text().strip():
        raise ValueError("overflow stub in analyzer")
    binary = folder / "mixie"
    image = binary.read_bytes()
    pieces = partition(folder, image)
    transparent_hints(src)
    (src / "Checked.antt").write_text(certificate(pieces))
    modules = ("AnalyzerRuns", "AnalyzerTest", "AnalyzerLoader", "AnalyzerSafety",
               "AnalyzerZero", "AnalyzerImage", "AnalyzerLaunch", "AnalyzerExit",
               "AnalyzerEntry", "AnalyzerReads", "AnalyzerSupply", "AnalyzerVerify",
               "AnalyzerCall", "AnalyzerInit", "AnalyzerCompare", "AnalyzerLoop",
               "AnalyzerSecond", "AnalyzerStack", "Clean")
    for module in modules:
        shutil.copy(MIR / f"native/{module}.antt", src)
    with lib.open("a") as out:
        out.write("pub mod Checked\n")
        out.writelines(f"pub mod {module}\n" for module in modules)
    for module in modules[1:]:
        check(folder, module)
    raw = subprocess.check_output(["antt", "nf", "--whole", "--step-limit", LIMIT,
                                   "src/Checked.antt", "image"], cwd=folder, text=True)
    fields = raw.strip().split(" ∷ ")
    if fields[-1] != "[]" or bytes(map(int, fields[:-1])) != image:
        raise ValueError("normalized image differs from ELF")
    entries = "\n".join(f.read_text() for f in folder.glob("Entries[0-9]*"))
    offsets = {int(i): int(off) for i, off in re.findall(
        r"\(function_item \(callee (\d+) C.no_args\)\) (\d+)", entries)}
    if set(offsets) != set(range(14)):
        raise ValueError(f"unexpected function survey: {offsets}")
    mutation(folder, image, offsets[0])
    if binary.read_bytes() != image:
        raise ValueError("file changed")
    subprocess.run([binary], cwd=folder, check=True, timeout=15)
    report = f"{len(pieces)} pieces, {len(image)} bytes, all 13 functions plus entry. Self-image and client matched.\n"
    shutil.copytree(src, dest / "src", dirs_exist_ok=True)
    for name in ("antt-project.json", "mixie"):
        (folder / name).replace(dest / name)
    (dest / "report.txt").write_text(report)
    print(report)


if __name__ == "__main__":
    dest = MIR.parent / "out/analyzer-native"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "report.txt").unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        build(dest, Path(tmp))
