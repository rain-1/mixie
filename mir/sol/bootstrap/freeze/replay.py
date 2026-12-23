"""Reproduce the two compiler images and six targets without a native build."""
import base64
import hashlib
import json
import lzma
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parents[1] / "futamura"
sys.path.insert(0, str(HERE))
from run import Store, apply, check_closure, require, target_checks, Program


def names():
    yield from ("manifest.json", "s", "cogen")
    for vm in ("acc", "stack"):
        yield from (vm, vm+"_second", vm+"_third")
        for i in range(3):
            for suffix in ("program", "first", "second", "third"):
                yield f"{vm}_{i}_{suffix}"


def bundle(path):
    files = {k: base64.b64encode((path/k).read_bytes()).decode() for k in names()}
    return lzma.compress(json.dumps(files, sort_keys=True).encode())


def replay(path):
    stats = json.loads((HERE/"results.json").read_bytes())
    files = json.loads(lzma.decompress((HERE/"stages.json.xz").read_bytes()))
    require(set(files) == set(names()), "unexpected bundle contents")
    for name in names():
        (path/name).write_bytes(base64.b64decode(files[name], validate=True))
    digest = hashlib.sha256((path/"manifest.json").read_bytes()).hexdigest()
    require(digest == stats["sha256"]["manifest"], "manifest mismatch")
    get = Store(path).get
    s, generator = get("s"), get("cogen")
    check_closure(generator, s, s)
    for vm in ("acc", "stack"):
        image = get(vm)
        compiler = apply(generator, image)
        check_closure(compiler, s, image)
        require(compiler == get(vm+"_second") == get(vm+"_third"), vm)
        for i in range(3):
            key = f"{vm}_{i}_"
            program = get(key+"program")
            target = apply(compiler, program)
            target_checks(target, Program.from_words(image), program)
            require(target == get(key+"first") == get(key+"second") == get(key+"third"), key)
        print("PASS", vm, "compiler and three targets", digest)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        replay(Path(tmp))
