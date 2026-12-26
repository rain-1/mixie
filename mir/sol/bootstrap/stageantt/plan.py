"""Specialize the pinned AnTT fast-kernel bytecode dispatch with Mixie's frozen cogen."""

from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "checked5"))
from specialize import Program, SpecializationRequest, decode, prove, verify
from backend import apply, pack
from law5.check import frozen
from stage_validator import validate

PINS = {
    "run": "9dded339b4b9cfcbd39b3b39ddca0aa29ff78e366a25c05f74df070d99c1e466",
    "code": "aa97344a039344d1d698fb3b40e2ff20143094e3b27c994c1ee2d4fff1f686bb",
    "native": "7f550d5574e5304d7dd7222681db904baa51d708ca7e650d393d29f95e5e3de0",
}
COGEN = "6f7fbb50b962ed840a2d7e578d1a20aadc1e3dd8ba2532199e1b68ab2a60fdb8"
SOURCE = "b123d384fbe714d82b7e675e69585b4f89b07356185c8312b596b3a115d6b560"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sources(root):
    files = {}
    for stem, digest in PINS.items():
        raw = (root / f"{stem}.rs").read_bytes()
        require(sha256(raw).hexdigest() == digest, f"unreviewed judge source: {stem}.rs")
        files[stem] = raw.decode()
    return files


def dispatch(files):
    """Lift only explicit arms of Machine::steps. Handler bodies stay upstream."""
    enum = files["code"].split("instructions!(", 1)[1].split(");", 1)[0]
    tags = re.findall(r"^    ([A-Z_]+),?$", enum, re.M)
    ops = re.findall(r'^    ([A-Z0-9_]+) = "', files["native"], re.M)
    body = files["run"].split("match pc.1 & 255 {", 1)[1].split("} } }", 1)[0]
    arms = {}
    for labels, call in re.findall(r"^ +([A-Z]+(?: \| [A-Z]+)*) => (self\..+),$", body, re.M):
        for label in labels.split(" | "):
            if label not in ("APPLY", "CHOOSE"):
                arms[1 + tags.index(label)] = (label, call)
    names = re.search(r"= natives!\(([A-Z ]+)\);", files["run"])[1]
    require("self.native(native::$op, pc, fp)" in body, "unexpected native dispatch")
    for name in names.split():
        tag = 1 + tags.index("NATIVE") + 1 + ops.index(name)
        arms[tag] = (name, f"self.native(native::{name}, pc, fp)")
    require(len(arms) == 27 and tags[-1] == "NATIVE", "dispatch shape changed")
    return arms


def interpreter(arms):
    """One dispatch. Static opcode and expected header, dynamic observed header.

    Zero means resume generic dispatch. A match returns a one-based arm index.
    """
    code = [("static", 1, 0), ("static", 2, 1), ("eq", 3, 0, 2),
            ("branch", 3, 6, 4), ("const", 4, 0), ("return", 4)]
    for index, tag in enumerate(arms, 1):
        pc = len(code)
        code.extend([("const", 4, tag), ("eq", 3, 1, 4), ("branch", 3, pc + 3, pc + 5),
                     ("const", 4, index), ("return", 4)])
    code.append(("refuse",))
    return Program(("word", "word"), 1, 5, tuple(code))


def compile_dispatch(arms):
    image = interpreter(arms).to_words()
    get = frozen(None)
    s, cogen = get("s"), get("cogen")
    require(sha256(pack(s)).hexdigest() == SOURCE and sha256(pack(cogen)).hexdigest() == COGEN,
            "wrong producer or generator")
    validate(cogen, s, s)
    compiler = apply(cogen, image)
    validate(compiler, s, image)
    return compiler


def select(image, header, packet, arms):
    """Read the selected handler from the residual jumps, never a trace result."""
    tag = header & 255
    require(tag in arms, "unsupported opcode")
    request = SpecializationRequest(image, ((0, tag), (1, header)), 1_000_000, 1)
    verify(image.to_words(), [tag, header], packet)
    linked = decode(packet)
    require(linked.request == request and not linked.static and len(linked.variants) == 1,
            "wrong packet")
    code = linked.variants[0].program.code
    require(code[:6] == (("const", 1, tag), ("const", 2, header), *image.code[2:6]),
            "dynamic guard was lost")
    pc = 6
    while code[pc][:2] == ("const", 4) and code[pc+1][0] != "return":
        op, *args = code[pc+2]
        require(op == "jump" and args[0] in (pc+3, pc+5), "unresolved dispatch")
        pc = args[0]
    require(code[pc][:2] == ("const", 4) and code[pc+1] == ("return", 4), "missing handler")
    index = code[pc][2]
    require(1 <= index <= len(arms) and list(arms)[index-1] == tag, "wrong Rust arm")
    return request, list(arms.values())[index-1]


def trace_rows(log):
    for line in log.splitlines():
        if line.startswith("MIXIE "):
            _, at, head, second, literal = line.split()
            yield int(at), int(head), int(second), int(literal)


def hot_paths(logs, arms, *, threshold=16, budget=32, width=12):
    """Pick disjoint frequent chains. Profiling controls opportunity only."""
    frequency = Counter()
    adjacent = defaultdict(Counter)
    for log in logs:
        before = None
        for at, head, _, _ in trace_rows(log):
            if at < 5 or head & 255 not in arms:
                before = None
                continue
            frequency[head] += 1
            if before is not None:
                adjacent[before][head] += 1
            before = head
    paths, used = [], set()
    for head, count in frequency.most_common():
        if count < threshold or len(used) >= budget:
            break
        path = []
        while head not in used and len(used) < budget and len(path) < width:
            path.append(head)
            used.add(head)
            if not adjacent[head]:
                break
            head, hits = adjacent[head].most_common(1)[0]
            if hits < threshold:
                break
        if path:
            paths.append(path)
    return paths


def stage(compiler, paths, arms, directory):
    """Produce one independently replayable packet per observed first word."""
    image = interpreter(arms)
    directory = directory.resolve()
    directory.mkdir()
    handlers, cases = {}, []
    for path in paths:
        for header in path:
            words = apply(compiler, [header & 255, header])
            req, arm = select(image, header, words, arms)
            handlers[header] = arm
            cases.append((req, words))
            (directory / f"{header}.bin").write_bytes(pack(words))
        print("selected", " ".join(handlers[h][0] for h in path), flush=True)
    require(cases, "no hot instructions")
    prove(directory, cases)
    return handlers


# The fast path executes the pinned handler expression, including any slow
# subcalls. Each successor comes from that expression, never from the profile.
ANCHOR = "            let pc = At(at, text.at(at).get());\n            self.tick();\n"
TRACE = (HERE / "trace.rs").read_text()


def rewrite(original, paths, handlers, audit=False):
    require(original.count(ANCHOR) == 1, "steps entry changed")
    lines = [ANCHOR]
    if audit:
        lines.append(TRACE)
    for path in paths:
        lines.append(f"            if pc.1 == {path[0]} {{\n")
        for i, header in enumerate(path):
            label, call = handlers[header]
            op = "NATIVE + native::" + label + " as u64" if call.startswith("self.native(") else label
            lines.append(f"                const {{ assert!({op} == {header & 255}); }}\n")
            if i:
                # On a mismatch, the next iteration starts at the *current*
                # frame and PC. It does not repeat the preceding effects.
                lines.append(f"""                if text.at(at).get() != {header} {{
                    continue;
                }}
                self.tick();
""")
            lines.append(f"                let pc = At(at, {header});\n")
            if audit:
                if i:
                    lines.append(TRACE)
                lines.append(f'                eprintln!("FAST {i} {header}");\n')
            lines.append(f"                (at, fp) = {call};\n")
        lines.append("                continue;\n            }\n")
    return original.replace(ANCHOR, "".join(lines))
