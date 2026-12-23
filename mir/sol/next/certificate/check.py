#!/usr/bin/env python3
"""Export and verify the portable Mixie optimizer certificate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
FORMAT = "mixie-optimizer-certificate/v1"
LIMIT = "400000000000"
THEOREMS = (
    "Build.Checked.executable",
    "Build.Analyzer.mir-correct",
    "Build.Analyzer.fixed",
    "Build.Client.correct-layout",
    "LoadedOptimizer.Final.execution",
    "LoadedOptimizer.Final.ready",
    "LoadedOptimizer.Final.runs_as",
    "LoadedOptimizer.Final.normal_exit",
)
BUILD = Path("projects/Build")
LOADED = Path("projects/LoadedOptimizer")
ELF = Path("mixie")
MANIFEST = Path("manifest.json")


def tracked(repo):
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=repo)
    return {repo / os.fsdecode(name) for name in files.split(b"\0") if name}


def export_projects(work, repo, rattle):
    native = repo / "out/analyzer-native"
    loaded = repo / "mir/sol/relocated-arena/loaded"
    generated = (
        native / "src",
        rattle / "rattle/build/mounts",
        rattle / "rattle/build/call-table/src",
        rattle / "rattle/build/x86-model",
    )
    allowed = tracked(repo) | tracked(rattle)
    projects = {native: BUILD, loaded: LOADED}
    pending = list(projects)
    while pending:
        source = pending.pop()
        relative = projects[source]
        dest = work / relative
        config = json.loads((source / "antt-project.json").read_text())
        for name, location in config.get("mounts", {}).items():
            dependency = (source / location).resolve()
            if dependency not in projects:
                if not dependency.is_relative_to(repo) and not dependency.is_relative_to(rattle):
                    raise ValueError(f"mount {name} is outside the Mixie and Rattle checkouts")
                projects[dependency] = Path("projects") / f"dependency-{len(projects):03d}"
                pending.append(dependency)
            config["mounts"][name] = os.path.relpath(projects[dependency], relative)
        src = (source / config.pop("src", "src")).resolve()
        if not src.is_dir():
            raise ValueError(f"missing source directory for {config['name']}")
        is_generated = any(src.is_relative_to(path) for path in generated)
        dest.mkdir(parents=True)
        (dest / "antt-project.json").write_text(json.dumps(config, indent=2) + "\n")
        for file in sorted(src.rglob("*.antt")):
            if file not in allowed and not is_generated:
                continue
            target = dest / "src" / file.relative_to(src)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)
    shutil.copyfile(native / ELF, work / ELF)
    shutil.copyfile(rattle / "LICENSE", work / "Rattle-LICENSE")


def inventory(root):
    files = {}
    if root.is_symlink() or not root.is_dir():
        raise ValueError("bundle must be a directory")
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):
            raise ValueError(f"bundle entry is not a regular file: {relative}")
        if relative == MANIFEST:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        files[relative.as_posix()] = {"bytes": path.stat().st_size, "sha256": digest}
    return files


def export(bundle):
    repo = next((path for path in HERE.parents if (path / "mir/STACK.md").is_file()), None)
    if repo is None:
        raise ValueError("export must be run with check.py from the Mixie checkout")
    if bundle.exists() or bundle.is_symlink():
        raise ValueError("export destination already exists")
    with tempfile.TemporaryDirectory(prefix="mixie-export-") as temp:
        work = Path(temp)
        export_projects(work, repo, (repo.parent / "rattle").resolve())
        for name in ("check.py", "README.md"):
            shutil.copyfile(HERE / name, work / name)
        files = inventory(work)
        manifest = {"format": FORMAT, "files": files}
        (work / MANIFEST).write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
        shutil.copytree(work, bundle)
    print(f"Exported {len(files)} files to {bundle}.")
    print(f"Manifest SHA-256: {hashlib.sha256((bundle / MANIFEST).read_bytes()).hexdigest()}")


def verify(bundle, expected_digest=None):
    actual = inventory(bundle)
    manifest_bytes = (bundle / MANIFEST).read_bytes()
    if expected_digest is not None and hashlib.sha256(manifest_bytes).hexdigest() != expected_digest:
        raise ValueError("manifest SHA-256 mismatch")
    manifest = json.loads(manifest_bytes)
    if (not isinstance(manifest, dict) or manifest.get("format") != FORMAT
            or not isinstance(manifest.get("files"), dict)):
        raise ValueError("unsupported manifest format")
    expected = manifest["files"]
    for required in (ELF, BUILD / "src/Checked.antt", LOADED / "src/Final.antt"):
        if required.as_posix() not in expected:
            raise ValueError(f"missing required manifest entry: {required}")
    missing = expected.keys() - actual.keys()
    unexpected = actual.keys() - expected.keys()
    if missing or unexpected:
        raise ValueError(f"file inventory mismatch (missing: {sorted(missing)}, unexpected: {sorted(unexpected)})")
    for name in actual:
        if actual[name] != expected[name]:
            raise ValueError(f"file size or SHA-256 mismatch: {name}")
    return len(actual)


def tamper_test(bundle, expected_digest):
    with tempfile.TemporaryDirectory(prefix="mixie-tamper-") as temp:
        copy = Path(temp) / "bundle"
        shutil.copytree(bundle, copy)
        elf = copy / ELF
        with elf.open("r+b") as stream:
            byte = stream.read(1)
            if not byte:
                raise ValueError("empty ELF")
            stream.seek(0)
            stream.write(bytes([byte[0] ^ 1]))
        try:
            verify(copy, expected_digest)
        except ValueError as error:
            if str(error) == f"file size or SHA-256 mismatch: {ELF}":
                print("Tamper test rejected a one-bit change to the ELF.")
                return
            raise
        raise ValueError("tamper test accepted a modified ELF")


def replay(bundle):
    with tempfile.TemporaryDirectory(prefix="mixie-replay-") as cache:
        env = dict(os.environ, ANTT_CACHE_DIR=cache)
        for project in (BUILD, LOADED):
            subprocess.run(
                ["antt", "check", "--step-limit", LIMIT, "-j", "3", "src"],
                cwd=bundle / project, env=env, check=True,
            )
        show = [flag for theorem in THEOREMS for flag in ("--show", theorem)]
        cmd = ["antt-core", "--kernel", "both", "--step-limit", LIMIT, "-j", "4",
               "--allow-native-ext", "nat,char,string", "--allow-axioms",
               "Prim.Axiom.lem,Prim.Axiom.ac", *show, cache]
        # The kernel prints full proof terms. Keep only the closure verdicts.
        closures = []
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
            for line in proc.stdout:
                if line.startswith(b"-- it rests on "):
                    closures.append(line.rstrip().endswith(b"; axioms: none"))
            if proc.wait():
                raise subprocess.CalledProcessError(proc.returncode, cmd)
        if closures != [True] * len(THEOREMS):
            raise ValueError("a required theorem is missing or depends on axioms")
        normalized = subprocess.check_output(
            ["antt", "nf", "--whole", "--step-limit", LIMIT, "src/Checked.antt", "image"],
            cwd=bundle / BUILD, env=env, text=True, encoding="utf-8",
        )
        fields = normalized.strip().split(" ∷ ")
        if len(fields) < 2 or fields[-1] != "[]":
            raise ValueError("Build.Checked.image did not normalize to a nonempty byte list")
        if bytes(map(int, fields[:-1])) != (bundle / ELF).read_bytes():
            raise ValueError("bundled ELF differs from Build.Checked.image")
    print(f"Both kernels checked {len(THEOREMS)} axiom-free conclusions. The ELF matches Build.Checked.image.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pack = commands.add_parser("export", help="assemble a new relocatable directory")
    pack.add_argument("bundle", type=Path)
    for command in ("verify", "tamper-test", "replay"):
        check = commands.add_parser(command)
        check.add_argument("bundle", type=Path)
        check.add_argument("--manifest-sha256", help="independently obtained manifest digest")
    args = parser.parse_args()
    try:
        if args.command == "export":
            export(args.bundle)
        else:
            count = verify(args.bundle, args.manifest_sha256)
            print(f"Verified size and SHA-256 for {count} files.", flush=True)
            if args.command == "tamper-test":
                tamper_test(args.bundle, args.manifest_sha256)
            if args.command == "replay":
                replay(args.bundle)
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
