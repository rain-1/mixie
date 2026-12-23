"""Check the B1 request layout of frozen Rattle compiler templates."""
import argparse
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BOOTSTRAP = HERE.parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(BOOTSTRAP / part) for part in ("freeze", "semantics")]
from freeze_store import Store
from reference import Program


def require(condition, message):
    if not condition:
        raise ValueError(message)


def payload(words, tag, start, size, name):
    require(len(words) >= 3 and words[0] == tag, f"{name}: wrong artifact framing")
    end = start(words) + size(words)
    require(end <= len(words), f"{name}: truncated payload")
    return words[start(words):end], end


def literal(words):
    return "[ " + ", ".join(map(str, words)) + " ]"


def check(directory):
    require((directory / "manifest.json").is_file(), f"{directory}: missing manifest")
    store = Store(directory)
    source = (HERE / "src/Lib.antt").read_text()
    claims = []

    for name in ("acc", "stack"):
        image = store.get(name)
        program = Program.from_words(image)
        slots = len(program.static)
        require(len(image) <= 1024 and slots <= 32 and set(program.static) <= {"word"},
                f"{name}: outside the word-template domain")
        for stage in ("second", "third"):
            label = f"{name}_{stage}"
            words = store.get(label)
            template, end = payload(words, 5, lambda w: 3 + w[1], lambda w: w[2], label)
            require(end == len(words) and words[1] > 0 and words[3] == 4,
                    f"{label}: malformed closure")
            claims.append(f"""
pub {name}-{stage}-template : prepared {literal(image)} {slots} ≡ {literal(template)}
{name}-{stage}-template = refl

pub {name}-{stage}-bind : (client : List ℕ) → {slots} ≡ length client →
    bind-words {5 + len(image)} {literal(template)} client ≡ direct-request {literal(image)} client
{name}-{stage}-bind client arity =
    serialized-agreement {literal(image)} {literal(template)} client {slots} {name}-{stage}-template arity
""")

        for index in range(3):
            prefix = f"{name}_{index}"
            client = store.get(f"{prefix}_program")
            require(len(client) == slots, f"{prefix}: incorrect client arity")
            for stage in ("first", "second", "third"):
                label = f"{prefix}_{stage}"
                words = store.get(label)
                request, end = payload(words, 2, lambda _: 3, lambda w: w[1], label)
                require(words[2] == 1 and end < len(words) and words[end] == len(words) - end - 1,
                        f"{label}: malformed residual framing")
                if stage == "first":
                    direct = request
                else:
                    require(request == direct, f"{label}: B1 request differs from first projection")
            claims.append(f"""
pub {name}-client-{index} : direct-request {literal(image)} {literal(client)} ≡ {literal(direct)}
{name}-client-{index} = refl
""")

    config = json.loads((HERE / "antt-project.json").read_text())
    config["mounts"] = {name: str((HERE / path).resolve())
                        for name, path in config["mounts"].items()}
    with tempfile.TemporaryDirectory(prefix="templatelaw5-") as directory:
        project = Path(directory)
        (project / "src").mkdir()
        (project / "antt-project.json").write_text(json.dumps(config))
        (project / "src/Lib.antt").write_text(source + "".join(claims))
        cache = project / "cache"
        result = subprocess.run(["antt", "check", project / "src"],
                                env={**os.environ, "ANTT_CACHE_DIR": str(cache)},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode:
            print(result.stdout, file=sys.stderr, end="")
            raise ValueError("AnTT template law or frozen serialization check failed")

        audit = ["request-agreement", "emitter-agreement", "serialized-agreement"]
        instances = re.findall(r"^pub (\S+) :", "".join(claims), re.MULTILINE)
        require(len(instances) == 14, "missing instance")
        audit.extend(instances)
        flags = [v for item in audit for v in ("--show", config["name"] + "." + item)]
        report = subprocess.run(["antt-core", "--kernel", "both", "--allow-native-ext", "nat",
                                 *flags, cache], text=True, stdout=subprocess.PIPE, check=True)
        lines = [line for line in report.stdout.splitlines() if line.startswith("-- it rests on ")]
        require(len(lines) == len(audit) and all(line.endswith("; axioms: none") for line in lines),
                "template audit incomplete or contains axioms")

    print(f"Both kernels checked {len(audit)} template claims, zero axioms.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        check(args.directory)
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"template check: {exc}\n")


if __name__ == "__main__":
    main()
