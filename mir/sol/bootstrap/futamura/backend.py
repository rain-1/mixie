"""Build and invoke the Rattle specializer. No interpreter or client dependencies."""
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = HERE.parents[3]
OUT = ROOT / "out/sw4"
sys.path[:0] = [str(BASE / p) for p in ("selfapply", "freeze", "semantics", "residual", "stagecheck")]
from compile import compile_units, RATTLE
from graph import Graph, image, pack, unpack, slice_arg
from reference import Program
from freeze_store import Store


def build():
    crates = [("core", RATTLE / "rattle/library/core/src/lib.rt"),
              ("analysis", BASE / "bta/analysis.rt"), ("emitter", BASE / "emitter/emit.rt"),
              ("optimizer", BASE / "selfapply/optimizer.rt"), ("template", BASE / "template/template.rt"),
              ("projection", HERE / "project.rt")]
    compile_units(OUT, crates)
    subprocess.run(["bash", HERE / "build.sh", OUT / "driver"], check=True)
    words = image([OUT / f"{name}.mir" for name, _ in crates], "projection::project")
    Graph(words)
    return words


def checked_input(subject):
    if not subject:
        raise ValueError("empty image")
    if subject[0] == 4:
        graph = Graph(subject)
        if graph.fixed is not None:
            raise ValueError("already bound")
    elif subject[0] == 1:
        program = Program.from_words(subject)
        if len(subject) > 1024 or len(program.static) > 32 or set(program.static) - {"word"}:
            raise ValueError("interpreter exceeds template domain")
    else:
        raise ValueError("unsupported image")


def native(subject, arg):
    checked_input(subject)
    if subject[0] == 4:
        checked_input(arg)
    raw = pack([len(subject), *subject, *arg])
    if len(raw) > 262144:
        raise ValueError("driver limit")
    proc = subprocess.run([OUT / "driver"], input=raw, stdout=subprocess.PIPE,
                          check=True, timeout=60)
    status, count, *words = map(int, proc.stdout.split())
    if status or not count or count != len(words) or count > 32768:
        raise ValueError(f"stage refused or incomplete: {status} {count}")
    return words


def apply(words, arg, capacity=32768, work_size=65536):
    tag, count, size = words[:3]
    if tag != 5 or len(words) != 3 + count + size:
        raise ValueError("incomplete closure")
    graph = Graph(words[3:3+count])
    bound = words[3+count:]
    if graph.fixed not in (2, 4) or not graph.folds:
        raise ValueError("unspecialized entry")
    if graph.fixed == 4:
        checked_input(arg)
    output = slice_arg([97] * capacity, False)
    work = slice_arg([0] * work_size, False)
    result = graph.run(slice_arg(bound), slice_arg(arg), output, work)
    status, used = result.fields
    data = output.fields[0].get()
    if used > capacity or status and used or any(x != 97 for x in data[used:]):
        raise ValueError("transaction failed")
    if status or not used:
        raise ValueError(f"refusal {status}")
    return list(data[:used])
