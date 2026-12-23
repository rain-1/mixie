"""Export the pinned Rattle reference frontend's MIR normal forms."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
MIR = HERE.parents[1]
ROOT = MIR.parent
RATTLE = ROOT.parent / "rattle"
REFERENCE = RATTLE / "rattle/reference"
ANTT = RATTLE / "antt/target/release/antt"
OUT = ROOT / "out/sol/frontend"
PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"

CALLS = {
    "countdown": {"countdown": ("countdown",)},
    "parity": {"even": ("odd",), "odd": ("even",)},
    "factorial": {"factorial": ("factorial",)},
    "fibonacci": {"fibonacci": ("fibonacci", "fibonacci")},
    "gcd": {"gcd": ("gcd",)},
}
OF_CODE = "of_code "
SYNTAX = "RattleLanguage.Syntax."
RECORD = re.compile(
    r"(\d+) record \{generics = record \{[^}]*\}; parameters = ([^;]*); "
    r"result = ([^;]*); variables = ([^;]*); body = ([^}]+)\}"
)
SYNTAX_ERROR = 'refused (RattleReference.Prelude.Failures.invalid "a syntax error")'
HEADER = """| Source / function | ID | Parameters → result | Locals | Storage | MIR operators | Recursive targets | Words recovery / first unsupported construct |
| --- | ---: | --- | ---: | --- | --- | --- | --- |
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def project(work):
    config = json.loads((REFERENCE / "antt-project.json").read_text(encoding="utf-8"))
    config["name"] = "SolFrontendProbe"
    config["mounts"] = {key: str((REFERENCE / path).resolve())
                        for key, path in config["mounts"].items()}
    config["mounts"].update(Mixer=str(MIR), RattleReference=str(REFERENCE.resolve()))
    (work / "antt-project.json").write_text(json.dumps(config), encoding="utf-8")
    src = work / "src"
    src.mkdir()
    template = (HERE / "Probe.antt.in").read_text(encoding="utf-8")
    cases = (*CALLS, "malformed")
    (src / "Lib.antt").write_text(
        "".join(f"mod {name.capitalize()}\n" for name in cases), encoding="utf-8"
    )
    for name in cases:
        source = (HERE / f"{name}.rt").read_text(encoding="utf-8")
        literal = json.dumps(source, ensure_ascii=False)
        (src / f"{name.capitalize()}.antt").write_text(
            template.replace("@SOURCE@", literal), encoding="utf-8"
        )
    return src


def normal_form(src, case, declaration, env):
    command = [ANTT, "nf", "--step-limit", "500000000", "-j", "3",
               src / f"{case.capitalize()}.antt", declaration]
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True,
                            text=True, encoding="utf-8")
    require(result.returncode == 0,
            f"{case}.{declaration}: antt exited {result.returncode}\n{result.stderr}")
    require(result.stdout.strip(), f"{case}.{declaration}: antt produced no output")
    return result.stdout


def cons_items(text):
    if text == "[]":
        return []
    require(text.endswith(" ∷ []"), f"expected a closed list, got {text[:160]}")
    return text.removesuffix(" ∷ []").split(" ∷ ")


def accepted_payload(text):
    text = text.strip()
    require(text.startswith("accepted (") and text.endswith(")"),
            f"expected nonempty accepted output, got {text[:160]}")
    return text[len("accepted ("):-1]


def emitted_functions(text):
    payload = accepted_payload(text)
    require(payload.startswith(OF_CODE) and payload.endswith(" ∷ []"),
            "missing function definitions in emitted MIR")
    records = payload.removeprefix(OF_CODE).removesuffix(" ∷ []").split(" ∷ " + OF_CODE)
    functions = {}
    for entry in records:
        match = RECORD.fullmatch(entry.replace(SYNTAX, ""))
        require(match, "expected a complete emitted function record")
        ident, parameters, result, variables, body = match.groups()
        require(ident not in functions, f"duplicate emitted ID {ident}")
        functions[ident] = (cons_items(parameters), result, cons_items(variables), body)
    return functions


def words_results(text):
    payload = accepted_payload(text)
    results = {}
    while payload != "[]":
        match = re.match(r"\((\d+), ((?:\d+ ∷ )+\[\]), (true|false)\) ∷ ", payload)
        require(match, "missing or invalid Words recovery result")
        ident, letters, recovered = match.groups()
        name = bytes(map(int, cons_items(letters))).decode("ascii")
        require(ident not in results, f"duplicate Words result for ID {ident}")
        results[ident] = (name, recovered == "true")
        payload = payload[match.end():]
    return results


def display_type(ty):
    return ty.removeprefix("int ")


def rows(case, emitted, words):
    functions = emitted_functions(emitted)
    observed = words_results(words)
    require(functions.keys() == observed.keys(), "MIR and Words output have different IDs")
    require(sorted(name for name, _ in observed.values()) == sorted(CALLS[case]),
            "missing or unexpected function names")
    output = []
    for ident, (parameters, result, variables, body) in functions.items():
        name, recovered = observed[ident]
        targets = re.findall(r"\bcall \d+ \(function (\d+) \[\]\)", body)
        require(len(targets) == len(re.findall(r"\bcall \d+", body)) and
                all(target in observed for target in targets) and
                tuple(observed[target][0] for target in targets) == CALLS[case][name],
                f"{name}: missing or unexpected recursive calls")
        operators = list(dict.fromkeys(re.findall(r"\bbinary (\([^)]+\)|\w+)", body)))
        first = re.match(r"seq \(block \(seq \(with_storage (\d+) ", body)
        require(first and not recovered, f"{name}: expected Words to refuse the outer block")
        scopes = len(re.findall(r"\bwith_storage\b", body))
        storage = (f"{scopes} scopes, "
                   f"{variables.count('non_null')} `non_null`, "
                   f"{variables.count('raw_pointer')} `raw_pointer` locals")
        signature = ", ".join(map(display_type, parameters)) + " → " + display_type(result)
        calls = ", ".join(f"{observed[target][0]} ({target})" for target in targets)
        ops = ", ".join(f"`{op.strip('()')}`" for op in operators)
        output.append(
            f"| {case}.rt / {name} | {ident} | `{signature}` | {len(variables)} | "
            f"{storage} | {ops} | {calls} | Refused at `block` → `with_storage {first[1]}` |\n"
        )
    return "".join(output)


def main():
    start = time.monotonic()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    rattle = subprocess.check_output(
        ["git", "-C", RATTLE, "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    require(rattle == PIN, f"Rattle must be at {PIN}, found {rattle}")
    require(ANTT.is_file(), f"missing {ANTT}; build the pinned tools with make -C mir tools")
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".run-", dir=OUT) as directory:
        work = Path(directory)
        src = project(work)
        env = dict(os.environ, ANTT_CACHE_DIR=str(work / "cache"))
        results = work / "results"
        results.mkdir()
        table = HEADER
        for case in CALLS:
            emitted = normal_form(src, case, "emitted", env)
            words = normal_form(src, case, "words", env)
            try:
                table += rows(case, emitted, words)
            except ValueError as error:
                raise ValueError(f"{case}: {error}") from error
            (results / f"{case}.mir").write_text(emitted, encoding="utf-8")
            (results / f"{case}.words.txt").write_text(words, encoding="utf-8")
        refused = normal_form(src, "malformed", "emitted", env)
        require(refused.strip() == SYNTAX_ERROR, "malformed.rt: expected a frontend syntax refusal")
        (results / "malformed.refused.txt").write_text(refused, encoding="utf-8")
        elapsed = time.monotonic() - start
        (results / "report.md").write_text(
            f"# Reference frontend export\n\nMixie `{revision}`  \nRattle `{rattle}`  \n"
            f"Export elapsed {elapsed:.3f} s\n\n{table}\n"
            "`malformed.rt` was refused at end of file with the function body still open.\n",
            encoding="utf-8",
        )
        destination = OUT / work.name.removeprefix(".")
        results.rename(destination)
    print(f"Exported five MIR files and recorded one syntax refusal in "
          f"{destination.relative_to(ROOT)} ({elapsed:.3f} s).")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Frontend export failed: {error}")
