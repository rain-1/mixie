"""Build the phase probe in an isolated copy of the pinned AnTT source."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "live"))
from build import ROOT, instrument


def edit(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f"{path}: expected one occurrence of {old!r}")
    path.write_text(source.replace(old, new))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=ROOT / "out/profile9/phases")
    parser.add_argument("--antt-root", type=Path, default=ROOT.parent / "rattle/antt")
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    source = work / "antt"
    shutil.copytree(args.antt_root, source, ignore=shutil.ignore_patterns(
        "target", ".git", "mathlib", "docs", "bench", "port", "editors",
    ), symlinks=True)
    instrument(source)
    proved = source / "kernels/proved"
    kernel = proved / "kernel/src"
    store = proved / "store/src"
    probe = store / "phase_probe.rs"
    (kernel / "live_probe.rs").rename(probe)
    edit(kernel / "lib.rs", "pub mod live_probe;", "pub use antt_proved_store::phase_probe as live_probe;")
    with (store / "lib.rs").open("a") as out:
        out.write("\npub mod phase_probe;\n")
    edit(proved / "src/lib.rs", "pub use antt_proved_kernel::live_probe::flush as flush_live_probe;",
         "pub use antt_proved_kernel::live_probe::{self, flush as flush_live_probe};")
    edit(probe, '[&str; 16]', '[&str; 23]')
    edit(probe, '    "head.open", "head.eager", "operation.lazy", "operation.strict",',
         '    "head.open", "head.eager", "operation.lazy", "operation.strict",\n'
         '    "input.read", "input.register", "kernel.replay", "kernel.part",\n'
         '    "kernel.prepare", "kernel.judge", "arena.build",')
    edit(store / "lib.rs", "fn build(a: &mut raw::Arena, cells: bool, flags: u8, tag: u8, aux: u64, kids: &[T]) -> T {",
         "fn build(a: &mut raw::Arena, cells: bool, flags: u8, tag: u8, aux: u64, kids: &[T]) -> T {\n"
         "    let _profile = phase_probe::enter(22);")
    proved_lib = proved / "src/lib.rs"
    marker = "    fn part(&mut self, shared: &Shared, told: &Told, p: &Part, frame: &[u8]) -> Result<(), Said> {"
    edit(proved_lib, marker, marker + "\n        let _profile = live_probe::enter(19);")
    marker = "let row = within(|| admit::prepare(m, &self.g, &told.levels, p, &plan));"
    edit(proved_lib, marker, "let row = within(|| {\n"
         "                    let _profile = live_probe::enter(20);\n"
         "                    admit::prepare(m, &self.g, &told.levels, p, &plan)\n"
         "                });")
    marker = "let answer = within(|| admit::judge(&mut self.m, &mut self.g, p, row));"
    edit(proved_lib, marker, "let answer = within(|| {\n"
         "                let _profile = live_probe::enter(21);\n"
         "                admit::judge(&mut self.m, &mut self.g, p, row)\n"
         "            });")
    cli = source / "crates/antt-core/src/lib.rs"
    edit(cli, "    let inputs = inputs.collect::<Result<Vec<_>, _>>().map_err(Fell::Said)?;",
         "    let inputs = {\n        let _profile = antt_proved::live_probe::enter(16);\n"
         "        inputs.collect::<Result<Vec<_>, _>>().map_err(Fell::Said)?\n    };")
    edit(cli, "        for (k, input) in inputs.iter().enumerate() {",
         "        let register = antt_proved::live_probe::enter(17);\n"
         "        for (k, input) in inputs.iter().enumerate() {")
    edit(cli, "        let (met, last) = all.check(&how)?;",
         "        drop(register);\n        let (met, last) = {\n"
         "            let _profile = antt_proved::live_probe::enter(18);\n"
         "            all.check(&how)?\n        };")
    env = dict(os.environ, CARGO_TARGET_DIR=str(work / "target"))
    subprocess.run(["cargo", "build", "--release", "--offline", "--locked", "-p", "antt-core"],
                   cwd=source, env=env, check=True)
    shutil.copy2(work / "target/release/antt-core", work / "phases")


if __name__ == "__main__":
    main()
