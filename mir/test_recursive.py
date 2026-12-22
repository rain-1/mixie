"""Run recursive MIR and compare a checker predicate with actual upstream Rust."""
from pathlib import Path
import re
import subprocess
import tempfile

from test import normal, negative


def marks(name):
    trace = normal("Recursive", name).replace("Mixer.Walk.", "")
    return trace.removesuffix(" ∷ []").split(" ∷ ")


def recursion():
    expected = [
        "enter-id 0", "allocated", "wrote 2", "enter-id 1", "loaded 2",
        "enter-id 2", "loaded 2", "wrote 1", "returning",
        "enter-id 1", "loaded 1", "enter-id 2", "loaded 1", "wrote 0", "returning",
        "enter-id 1", "loaded 0", "returning", "wrote 1", "returning",
        "wrote 2", "returning", "freed", "returning", "answer true",
    ]
    assert marks("source") == marks("optimized") == expected
    assert marks("denied") == expected[:5] + ["returning", "freed", "returning", "answer false"]
    assert marks("leaf")[-1] == "answer true"
    assert marks("bad-pointer") == marks("original-fault") == ["enter-id 1", "invalid"]
    body = normal("Recursive", "residual")
    assert body.count("cond (copy 0)") == 1
    assert body.count("call 4 (function 1 [])") == 1
    assert body.count("call 4 (function 2 [])") == 1
    print("Recursive calls, shared stack mutation, restoration, both modes and fault passed.")


def kernel():
    # Build just the predicate from the pinned checkout. Fail if its
    # shape changes instead of falling back to a second reimplementation.
    kernel_dir = Path("../../rattle/antt/kernels/proved/kernel/src")
    source = (kernel_dir / "rewrite.rs").read_text()
    predicate = re.search(r"^pub fn is_plain\(k: u8\) -> bool \{[^{}]*\}", source, re.M)
    if predicate is None:
        raise RuntimeError("Cannot locate the upstream is_plain predicate")
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)
        program = path / "probe.rs"
        program.write_text(
            (kernel_dir / "tag.rs").read_text() + "\n" + predicate.group() +
            '\nfn main() { for k in (0..=u8::MAX).rev() { println!("{}", is_plain(k)); } }\n'
        )
        subprocess.run(["rustc", "--edition=2021", program, "-o", path / "probe"], check=True)
        reference = subprocess.check_output([path / "probe"], text=True).splitlines()
    assert len(reference) == 256
    for name in ("original", "specialized"):
        values = normal("Kernel", name)
        assert re.findall(r"some (true|false)", values) == reference and "none" not in values
    print("All 256 tags agreed between upstream Rust is_plain, MIR and specialized MIR.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled.")
    kernel()
    recursion()
    negative("Safety", "≡ seq invoke test", "≡ seq invoke (literal true)", "result")
    print("AnTT refused to preserve a stale fact across a call result.")
