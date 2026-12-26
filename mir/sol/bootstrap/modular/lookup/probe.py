"""Build a diagnostic antt-core in an isolated copy. It never grants acceptance."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

COUNTERS = """
static READS: std::sync::Mutex<std::collections::BTreeMap<u64, u64>> =
    std::sync::Mutex::new(std::collections::BTreeMap::new());

pub fn body_reads() -> std::collections::BTreeMap<u64, u64> {
    std::mem::take(&mut *READS.lock().unwrap())
}
"""
COUNT = """        let result = kid(it, 1);
        if !is_none(result) {
            *READS.lock().unwrap().entry(aux(c)).or_default() += 1;
        }
        result"""
REPORT = """
    for (id, n) in antt_proved::body_reads() {
        let item = ItemRef::Def(DefId(u32::try_from(id).unwrap()));
        let name = if id < u64::from(BUILT_IN) { name_of(g, item) } else { held.name(item) };
        eprintln!("READS {} {} {}", id, n, name);
    }
"""


def edit(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f"source drift in {path.name}")
    path.write_text(source.replace(old, new))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(root, work):
    work.mkdir(parents=True)
    source = work / "antt"
    shutil.copytree(root, source, ignore=shutil.ignore_patterns(
        "target", ".git", "mathlib", "docs", "bench", "port", "editors"))
    core = source / "crates/antt-core/src/lib.rs"
    proved = source / "kernels/proved/src/lib.rs"
    globals_rs = source / "kernels/proved/kernel/src/globals.rs"
    pins = {str(p.relative_to(source)): digest(p) for p in (globals_rs, core, proved, source / "Cargo.lock")}
    edit(globals_rs, "        kid(it, 1)", COUNT)
    with globals_rs.open("a") as out:
        out.write(COUNTERS)
    with proved.open("a") as out:
        out.write("\npub use antt_proved_kernel::globals::body_reads;\n")
    marker = "    let (items, stack) = (held.declared().len(), g.limits().stack);"
    edit(core, marker, marker + REPORT)
    env = dict(os.environ, CARGO_TARGET_DIR=str(work / "target"), CARGO_PROFILE_RELEASE_LTO="false",
               CARGO_PROFILE_RELEASE_CODEGEN_UNITS="16", CARGO_PROFILE_RELEASE_OPT_LEVEL="1")
    subprocess.run(["cargo", "build", "--release", "--offline", "--locked", "-j", "4", "-p",
                    "antt-core"], cwd=source, env=env, check=True)
    shutil.copy2(work / "target/release/antt-core", work / "count-reads")
    (work / "pins.json").write_text(json.dumps(pins, indent=2) + "\n")


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
