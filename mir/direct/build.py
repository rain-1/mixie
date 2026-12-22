"""Build the real antt-core with the evaluator specialized in Rust MIR."""
from pathlib import Path
import os
import re
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ANTT = ROOT.parent / "rattle/antt"
SOURCE = ANTT / "kernels/proved/kernel/src"
WORK = ROOT / "out/direct"
TARGET = WORK / "target"


def run(*cmd, **kwargs):
    subprocess.run(cmd, check=True, cwd=ANTT, **kwargs)


def prepare():
    # Grant rustc two private item identities per selected signature. The
    # bodies are supplied solely from the original optimized_mir provider.
    # This intentionally recognizes only the pinned kernel's simple headers.
    dest = WORK / "src"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(SOURCE, dest)
    for file in dest.rglob("*.rs"):
        if re.search(r"mixie[01]_", file.read_text()):
            raise RuntimeError(f"reserved version name in {file}")
    # Cargo tracks this root via the dep-info of the wrapper. Always
    # rebuild the kernel, including when only the driver has changed.
    (dest / "lib.rs").touch()
    policy = {}
    for module in ("eval", "code", "advice::code", "advice::eval", "knot"):
        file = dest / (module.replace("::", "/") + ".rs")
        source = file.read_text()
        entries = list(re.findall(
            r"^(?:pub )?fn (\w+)\(([^()]*)\)([^{};]*)\{", source, re.M))
        if module == "knot":
            # The knot! macro prepends the machine argument and checks the stack.
            entries += [(name, "m: &mut M, " + args, ret) for name, args, ret in
                        re.findall(r"^    (\w+) = \w+::\w+\(([^()]*)\)([^;]*);", source, re.M)]
        extra = []
        for name, args, ret in entries:
            if "eager: bool" not in args:
                continue
            params = [arg.strip() for arg in args.rstrip(", \n").split(",")]
            slot = params.index("eager: bool")
            if any(not re.fullmatch(r"(?:mut )?\w+: [\w& <>:]+", p) for p in params):
                raise ValueError(f"unsupported signature {name}: {params}")
            policy[f"{module}::{name}"] = slot
            for bit in (0, 1):
                extra.append(f"""#[allow(dead_code, unused_mut, unused_variables)]
fn mixie{bit}_{name}({args}){ret}{{ unreachable!() }}
""")
        if not extra:
            raise ValueError(f"no targets found in {file}")
        file.write_text(source + "\n" + "\n".join(extra))
    (WORK / "policy").write_text("".join(f"{k} {v}\n" for k, v in sorted(policy.items())))
    return policy


def build():
    WORK.mkdir(exist_ok=True, parents=True)
    lib = Path(subprocess.check_output(["rustc", "--print", "sysroot"], cwd=ANTT, text=True).strip()) / "lib"
    run("rustc", "--edition=2024", HERE / "driver.rs", "-L", lib,
        "-C", f"link-arg=-Wl,-rpath,{lib}", "-o", WORK / "driver")
    env = dict(os.environ, CARGO_INCREMENTAL="0", CARGO_TARGET_DIR=str(TARGET))
    env.pop("RUSTC_WORKSPACE_WRAPPER", None)
    env.pop("RUSTC_WRAPPER", None)
    cmd = ["cargo", "build", "--locked", "-j4", "-p", "antt-core"]
    run(*cmd, env=env)
    shutil.copy2(TARGET / "debug/antt-core", WORK / "stock")
    policy = prepare()
    trace = WORK / "trace"
    for folder in (trace, WORK / "typed", WORK / "raw"):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir()
    for file in ("before.mir", "kernel.mir", "candidate"):
        (WORK / file).unlink(missing_ok=True)
    env.update(RUSTC_WORKSPACE_WRAPPER=str(HERE / "wrapper.py"), MIXIE_WORK=str(WORK),
               MIXIE_TRACE=str(trace), MIXIE_POLICY=str(WORK / "policy"), MIXIE_SOURCE=str(SOURCE))
    run(*cmd, env=env)
    if not (WORK / "kernel.mir").exists() or not list(trace.iterdir()):
        raise RuntimeError("Cargo did not run the kernel driver")
    shutil.copy2(TARGET / "debug/antt-core", WORK / "candidate")
    print(f"Built {WORK}/candidate with {len(policy)} mode parameters")


if __name__ == "__main__":
    build()
