"""Build a disposable AnTT CLI with a stopwatch around its existing normalizer."""
import argparse
import hashlib
from pathlib import Path
import os
import shutil
import subprocess

PIN = "86f6832d1af3f2ec54066d524eee093f9a145115e28966e28763e14e4166088d"
CALL = "checked.normal_form_keeping_proofs(name, (LONG_NORMAL_FORM, whole))"
TIMED = """{
    let mut result = None;
    for _ in 0..11 {
        let start = std::time::Instant::now();
        let answer = @call;
        let ns = start.elapsed().as_nanos();
        if let Ok((text, _)) = &answer {
            eprintln!("MINI-NF {ns} {text}");
        } else {
            return answer;
        }
        result = Some(answer);
    }
    result.expect("nonempty timing series")
}""".replace("@call", CALL)


def build(source, work):
    source, work = source.resolve(), work.resolve()
    if work.is_relative_to(source):
        raise ValueError("use a new workspace outside AnTT")
    work.mkdir(parents=True)
    for name in ("Cargo.toml", "Cargo.lock", "rust-toolchain.toml"):
        shutil.copyfile(source/name, work/name)
    for name in ("crates", "kernels", "tools/agda2antt"):
        shutil.copytree(source/name, work/name, symlinks=(name == "tools/agda2antt"),
                        ignore=shutil.ignore_patterns("target"))
    path = work/"crates/antt-cli/src/lib.rs"
    if hashlib.sha256(path.read_bytes()).hexdigest() != PIN or path.read_text().count(CALL) != 1:
        raise ValueError("unreviewed AnTT CLI")
    path.write_text(path.read_text().replace(CALL, TIMED))
    env = dict(os.environ, CARGO_TARGET_DIR=str(work/"target"), CARGO_PROFILE_RELEASE_LTO="off",
               CARGO_PROFILE_RELEASE_CODEGEN_UNITS="16")
    subprocess.run(["cargo", "build", "--release", "--offline", "--locked", "-j", "2", "-p", "antt"],
                   cwd=work, env=env, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    build(args.source, args.work)
