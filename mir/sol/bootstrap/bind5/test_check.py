"""Mutation checks for an existing sealed source-Futamura run."""
import argparse
import json
import lzma
from pathlib import Path
import shutil
import tempfile

from check import EVIDENCE, ROOT, verify, verify_files


def rejected(action, message):
    try:
        action()
    except ValueError as error:
        if message in str(error):
            return
        raise AssertionError(f"expected {message!r}, got {error!r}") from error
    raise AssertionError(f"accepted mutation: {message}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    build = ROOT / "out/sw4"
    verify(args.directory, build)
    recorded = json.loads((EVIDENCE / "results.json").read_bytes())
    with lzma.open(EVIDENCE / "stages.json.xz", "rt") as handle:
        archive = json.load(handle)

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        directory = root / "run"
        shutil.copytree(args.directory, directory)

        def check():
            verify_files(directory, recorded, archive)

        for name, substitute in (
            ("s", "cogen"),
            ("acc", "stack"),
            ("acc_second", "stack_second"),
            ("acc_0_program", "acc_1_program"),
            ("stack_1_third", "stack_0_third"),
        ):
            shutil.copyfile(args.directory / substitute, directory / name)
            rejected(check, f"{name} digest")
            shutil.copyfile(args.directory / name, directory / name)

        path = directory / "manifest.json"
        manifest = json.loads(path.read_bytes())
        entries = manifest["artifacts"]
        entries["acc_0_third"]["parents"][0] = ["acc_second", entries["acc_second"]["commitment"]]
        path.write_text(json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n")
        rejected(check, "pinned manifest digest")
        shutil.copyfile(args.directory / path.name, path)

        path = directory / "results.json"
        results = json.loads(path.read_bytes())
        results["sha256"]["driver"] = "0" * 64
        path.write_text(json.dumps(results))
        rejected(check, "run results")
        shutil.copyfile(args.directory / path.name, path)

        check()
        (directory / "stack_2_third").unlink()
        rejected(check, "run directory entries")

        bad_build = root / "build"
        bad_build.mkdir()
        (bad_build / "driver").write_bytes(b"stale native driver")
        rejected(lambda: verify(args.directory, bad_build), "driver mismatch")

    print("Source-Futamura binding mutation checks passed")


if __name__ == "__main__":
    main()
