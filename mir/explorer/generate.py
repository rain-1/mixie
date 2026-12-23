"""Generate the static explorer from the local proof project and checked ELF."""
import base64
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MIR = HERE.parent
sys.path.insert(0, str(MIR / "native"))
from build import LIMIT


def words(module, field):
    return list(map(int, re.search(rf"^{field} = \[ (.*?) \]$", module, re.M)[1].split(", ")))


def generate(project, dest):
    image = (project / "mixie").read_bytes()
    normalized = subprocess.check_output(
        ["antt", "nf", "--whole", "--step-limit", LIMIT, "src/Checked.antt", "image"],
        cwd=project, text=True).strip().split(" ∷ ")
    if normalized[-1] != "[]" or bytes(map(int, normalized[:-1])) != image:
        raise ValueError("Executable differs from Build.Checked.image")
    entry = struct.unpack_from("<Q", image, 24)[0]
    # The generated ELF maps file offsets directly onto relative addresses.
    headers, = struct.unpack_from("<Q", image, 32)
    width, count = struct.unpack_from("<HH", image, 54)
    for n in range(count):
        kind, flags, offset, addr, _, length = struct.unpack_from("<IIQQQQ", image, headers + n * width)
        if kind == 1 and flags & 1 and addr <= entry < addr + length:
            start = offset + entry - addr
            break
    else:
        raise ValueError("No executable entry")
    asm = subprocess.check_output([
        "objdump", "-D", "-b", "binary", "-m", "i386:x86-64", "-Mintel", "--no-show-raw-insn",
        f"--start-address={start}", f"--stop-address={start + 160}", "mixie"], cwd=project, text=True)
    client = (project / "src/Client.antt").read_text()
    analyzer = (project / "src/Analyzer.antt").read_text()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=MIR, text=True).strip()
    data = dict(revision=revision, image=base64.b64encode(image).decode(), start=start, entry=entry,
                asm="\n".join(line.strip() for line in asm.splitlines() if re.match(r"^\s*[0-9a-f]+:", line)),
                source=(MIR / "mvp/abstract/relocated.mir").read_text(),
                optimizer=(MIR / "mvp/analyze.word").read_text(),
                residual=client.split("\noutput = ")[1].split("\n\n")[0].replace("(seq ", "\n    (seq "),
                before=words(client, "supplied"), after=words(client, "returned"),
                selfWords=len(words(analyzer, "returned")), budget=int(re.search(r"^budget = (\d+)", analyzer, re.M)[1]))
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "explorer.css", "explorer.js"):
        shutil.copy(HERE / name, dest)
    (dest / "data.js").write_text("const proof = " + json.dumps(data) + ";\n")


if __name__ == "__main__":
    generate(MIR.parent / "out/analyzer-native", Path(sys.argv[1]))
