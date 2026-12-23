"""Compare recursive Delannoy boundary and interior cases with Scheme."""
from pathlib import Path
import tempfile

from check import SOURCES, compiler_path, original, prepare_core, run

CASES = (
    ((0, 0), 1),
    ((0, 4), 1),
    ((4, 0), 1),
    ((1, 1), 3),
    ((1, 2), 5),
    ((2, 1), 5),
    ((2, 2), 13),
    ((6, 6), 8989),
)


def main():
    expected = original([("delannoy", dims) for dims, _ in CASES])
    for (dims, known), scheme in zip(CASES, expected, strict=True):
        if scheme != known:
            raise ValueError(f"Delannoy{dims} Scheme gave {scheme}, expected {known}")

    compiler = compiler_path()
    with tempfile.TemporaryDirectory(prefix="rattle-grid-") as temp:
        work = Path(temp)
        core = prepare_core(work, compiler)
        src = work / "grid_regression.rt"
        main_body = "\n".join(
            f"    if delannoy({x}, {y}) != {want}u64 {{ return {code}; }}"
            for code, (((x, y), _), want) in enumerate(zip(CASES, expected, strict=True), 1)
        )
        src.write_text(SOURCES["delannoy"].read_text() +
                       f"\nfn main() -> u8 {{\n{main_body}\n    0\n}}\n")
        mir = src.with_suffix(".mir")
        result = src.with_suffix(".result")
        exe = src.with_suffix(".elf")
        opts = ["--crate-name", "grid_regression", "--output"]
        run(compiler, "mir", *opts, mir, "--interface", work / "core.rti",
            "--codegen-interface", work / "core.rtc", src)
        run(compiler, "interpret", *opts, result, work / "core.mir", mir)
        if result.read_text().strip() != "returned 0":
            raise ValueError(f"Delannoy MIR grid regression failed: {result.read_text()}")
        run(compiler, "build", "--unproved", "--library-crates", "core", *opts, exe,
            f"core={core}", f"grid_regression={src},core")
        run(exe)
    print(f"Delannoy passed {len(CASES)} grid regressions (Scheme, MIR, native)")


if __name__ == "__main__":
    main()
