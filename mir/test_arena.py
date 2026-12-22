"""Cross-check the manual MIR translations against the sibling AnTT checkout."""
import itertools
import json
from pathlib import Path
import re
import subprocess
import tempfile

from test import normal, negative

ANTT = Path("../../rattle/antt").resolve()
PROVED = ANTT / "kernels/proved"


def checked(cmd, **kwargs):
    out = subprocess.run(cmd, text=True, capture_output=True, **kwargs)
    if out.returncode:
        raise RuntimeError(f"{cmd[0]} failed\n{(out.stderr + out.stdout)[:2000]}")
    return out.stdout


def rust_results(tmp, pairs):
    """Compile the real store and unmodified predicate with overflow checks on."""
    source = (PROVED / "kernel/src/check_data.rs").read_text()
    predicate = re.search(r"^fn same_labels\(a: T, b: T\) -> bool \{.*?^\}", source, re.M | re.S)
    if not predicate:
        raise RuntimeError("Cannot locate same_labels in check_data.rs")
    flags = ["rustc", "--edition=2024", "-C", "overflow-checks=yes"]
    lib = tmp / "libstore.rlib"
    checked(flags + ["--crate-type=rlib", "--crate-name=store", PROVED / "store/src/lib.rs",
                     "-o", lib], cwd=ANTT)
    harness = tmp / "labels.rs"
    harness.write_text("""
use store::{T, Heap, mk, len, kid, aux};
""" + predicate.group() + """
fn node(h: &mut Heap, xs: &[u64]) -> T {
    let labels: Vec<T> = xs.iter().map(|&x| mk(h, 21, x, &[])).collect();
    mk(h, 7, 0, &labels)
}
fn main() {
    // SAFETY: all handles stay in this function and the heap is never reset.
    let (mut h, _memo) = unsafe { store::new(false, 0, 8 << 20) };
    let cases: &[(&[u64], &[u64])] = &[
""" + "".join(f"        (&{list(a)}, &{list(b)}),\n" for a, b in pairs) + """
    ];
    for &(a, b) in cases {
        let x = node(&mut h, a);
        let y = node(&mut h, b);
        println!("{}", len(x) == len(y) && same_labels(x, y));
    }
}
""")
    checked(flags + [harness, "--extern", f"store={lib}", "-o", tmp / "labels"], cwd=ANTT)
    return checked([tmp / "labels"]).splitlines()


def project(tmp):
    config = json.loads(Path("antt-project.json").read_text())
    config["name"] = "Samples"
    config["mounts"] = {k: str(Path(v).resolve()) for k, v in config["mounts"].items()}
    config["mounts"]["Mixer"] = str(Path.cwd())
    (tmp / "antt-project.json").write_text(json.dumps(config))
    (tmp / "src").mkdir()
    return tmp / "src/Lib.antt"


def vector(xs):
    xs = list(xs)
    return "[ " + ", ".join(map(str, xs)) + " ]" if xs else "[]"


def labels(tmp, lib):
    values = [(), (0,), (7,), (7, 7), (0, 7), (7, 0)]
    pairs = list(itertools.product(values, repeat=2))
    wide = (2**64 - 1, 0, 2**48, 2**32 + 3)
    pairs.extend([(wide, wide), (wide, wide[:-1] + (3,)), ((0,), (2**63,))])
    expected = rust_results(tmp, pairs)
    assert expected == [str(a == b).lower() for a, b in pairs]
    text = """from Mixer.Labels use check
from std.Bool use true, false
from std.List use [], ◌∷◌
from std.Option use some
from std.Path use refl, ◌≡◌
"""
    for i, ((a, b), want) in enumerate(zip(pairs, expected, strict=True)):
        # Reverse the RHS in storage, not in the logical comparison.
        # This gives identical labels distinct handles.
        left = vector(range(len(a)))
        right = vector(reversed(range(len(a), len(a) + len(b))))
        aux = vector(a + b[::-1])
        text += f"pub pair{i} : check {left} {right} {aux} ≡ some {want}\npair{i} = refl\n"
    lib.write_text(text)
    checked(["antt", "check", lib])
    print(f"All {len(pairs)} ordered label comparisons matched the actual Rust term store.")


def binders(lib):
    for inner, required in itertools.product((False, True), repeat=2):
        target = "Blue" if required else "Red"
        var = "y" if inner else "x"
        lib.write_text(f"""pub data Red : Type 0 where
  red : Red
pub data Blue : Type 0 where
  blue : Blue
pub choose : Red → Blue → {target}
choose = λ x y. {var}
""")
        out = subprocess.run(["antt", "check", lib], text=True, capture_output=True)
        if inner == required:
            assert out.returncode == 0, out.stderr[:600]
        else:
            log = out.stdout + out.stderr
            assert out.returncode == 1 and "TypeMismatch" in log and "choose" in log, log[:800]
        fn = normal("ProjectScope", "second-binder" if inner else "first-binder")
        assert fn.count("cond (copy 0)") == 1
        returns = re.findall(r"constant bool (\d+)", fn)
        assert len(returns) == 2 and int(returns[0 if required else 1]) == (out.returncode == 0)
    print("Both residual functions matched AnTT on all four binder/type choices.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled.")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        lib = project(tmp)
        labels(tmp, lib)
        binders(lib)
    negative("Labels", "≡ some false\nwide = refl", "≡ some true\nwide = refl", "wide")
    print("AnTT refused to conflate labels differing only in their high bits.")
