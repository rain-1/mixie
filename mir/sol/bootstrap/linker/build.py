"""Feed S1's actual edited targets into an isolated copy of the rustc provider."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DIRECT = ROOT / "mir/direct"
PLAN = ROOT / "out/sw3/edits.json"
TYPED = ROOT / "out/typed3/graph.json"
sys.path.insert(0, str(HERE.parent / "bridge"))
import control
sys.path.insert(0, str(HERE.parent / "selfapply"))
import generated


def verified_plan():
    actual = json.loads(PLAN.read_bytes())
    expected, counts, _ = control.compare(ROOT / "out/direct", generated.emit, TYPED)
    if actual != json.loads(json.dumps(expected)):
        raise ValueError("stored plan differs from S1")
    rows = {}
    for row in actual:
        if row["edit"] is None:
            continue
        key = (row["caller"], row["block"])
        if key in rows:
            raise ValueError("duplicate edit")
        op, target = row["edit"]
        rows[key] = f"{op} {target}"
    if len(rows) != sum(counts.values()):
        raise ValueError("incomplete plan")
    return "".join(f"{name} {pc} {edit}\n" for (name, pc), edit in sorted(rows.items()))


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("unexpected driver version: " + old)
    return text.replace(old, new)


LOOKUP = """
fn planned(name: &str, pc: usize, op: &str) -> &'static str {
    let prefix = format!("{name} {pc} {op} ");
    include_str!("plan").lines().find_map(|s| s.strip_prefix(&prefix))
        .unwrap_or_else(|| panic!("missing generated edit {prefix}"))
}
"""


def driver(source):
    source = replace(source, "struct Driver;", LOOKUP + "\nstruct Driver;")
    source = replace(source, "let mut changes = Vec::new();",
                     "let owner = tcx.def_path_str(id.to_def_id());\n    let mut changes = Vec::new();")
    source = replace(source, "let target = targets.target_for_value(bit as u128);", """
                    let pc: usize = planned(&owner, bb.index(), "jump").parse().unwrap();
                    let target = [no, yes].into_iter().find(|dest| dest.index() == pc).unwrap();
                    assert_eq!(target, targets.target_for_value(bit as u128));""")
    return replace(source, "let chosen = pair[bit as usize];", """
                let dest = planned(&owner, bb.index(), "call");
                let chosen = pair.into_iter().find(|d| tcx.def_path_str(d.to_def_id()) == dest).unwrap();
                assert_eq!(chosen, pair[bit as usize]);""")


def main():
    plan = verified_plan()
    base = Path(tempfile.mkdtemp(prefix="link3-", dir=ROOT / "out"))
    print(base, flush=True)
    src = base / "direct"
    shutil.copytree(DIRECT, src, ignore=shutil.ignore_patterns("__pycache__"))
    (src / "plan").write_text(plan)
    rust = src / "driver.rs"
    rust.write_text(driver(rust.read_text()))
    build = src / "build.py"
    text = replace(build.read_text(), "ROOT = HERE.parents[1]", f"ROOT = Path({str(ROOT)!r})")
    build.write_text(replace(text, 'WORK = ROOT / "out/direct"', 'WORK = HERE.parent / "work"'))
    env = dict(os.environ, PYTHONPATH=str(base), CARGO_NET_OFFLINE="true")
    subprocess.run([sys.executable, "-B", build], env=env, check=True)
    work = base / "work"
    if (work / "policy").read_bytes() != (ROOT / "out/direct/policy").read_bytes():
        raise ValueError("policy changed")
    # Independently re-audit the resulting rustc dumps and every recovered target.
    fresh, counts, _ = control.compare(work, generated.emit)
    if json.loads(json.dumps(fresh)) != json.loads(PLAN.read_bytes()):
        raise ValueError("linked build does not match S1 plan")
    for binary in ("stock", "candidate"):
        subprocess.run([sys.executable, "-B", HERE.parent / "corpus/replay.py",
                        "--checker", work / binary], cwd=ROOT, check=True)
    (ROOT / "out/sw3/linked.txt").write_text(str(work) + "\n")
    print(f"Linked generated edits {dict(counts)} in {work}")


if __name__ == "__main__":
    main()
