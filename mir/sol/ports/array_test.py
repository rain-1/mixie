"""Cross-check the seven new slice ports and require MIR overflow diagnostics."""
from pathlib import Path
import tempfile

from check import SOURCES, compiler_path, original, prepare_core, run

MAX = 2**64 - 1
CASES = {
    "stair-cost": [(7, 1), (2, 8, 1), (MAX, 0)],
    "take-ends-of-pair": [(3, 5), (1, 2, 9), (MAX, 1)],
    "segment-products": [(1, 2), (3, 0, 4), (MAX, 0)],
    "pair-or-pay": [(9, 2), (2, 9), (7, 7), (0, MAX)],
    "broken-bridge": [(1,), (2,), (0, 1), (1, 0), (0, 1, 0), (0, 0, 0)],
    "tilings-with-holes": [(1,), (0, 0), (0, 1), (1, 0), (2, 2), (0, 0, 1, 0, 0)],
    "decode-digits": [(0, 1), (1, 0), (2, 6), (2, 7), (2, 0), (3, 0), (1, 0, 1)],
}


def main():
    compiler = compiler_path()
    with tempfile.TemporaryDirectory(prefix="rattle-arrays-") as temp:
        work = Path(temp)
        core = prepare_core(work, compiler)

        def interpret(crate, text):
            src = work / f"{crate}.rt"
            src.write_text(text)
            mir = src.with_suffix(".mir")
            result = src.with_suffix(".result")
            opts = ["--crate-name", crate, "--output"]
            run(compiler, "mir", *opts, mir, "--interface", work / "core.rti",
                "--codegen-interface", work / "core.rtc", src)
            run(compiler, "interpret", *opts, result, work / "core.mir", mir)
            return result.read_text().splitlines()

        requests = [(name, xs) for name, cases in CASES.items() for xs in [(), (0,), (9,), *cases]]
        answers = original(requests)
        parts = [SOURCES[name].read_text() for name in CASES]
        parts.append("fn main() -> u8 {")
        for code, ((name, xs), expected) in enumerate(zip(requests, answers, strict=True), 1):
            values = ", ".join(map(str, xs))
            call = f"{name.replace('-', '_')}(&[{values}])"
            parts.append(f"    if {call} != {expected}u64 {{ return {code}; }}")
        parts.append("    0\n}")
        result = interpret("arrays", "\n".join(parts))
        if result != ["returned 0"]:
            raise ValueError(f"array MIR failed: {result}")
        exe = work / "arrays.elf"
        run(compiler, "build", "--unproved", "--library-crates", "core", "--crate-name",
            "arrays", "--output", exe, f"core={core}", f"arrays={work / 'arrays.rt'},core")
        run(exe)
        print(f"{len(requests)} array comparisons passed in Scheme, MIR and native execution")

        for op, xs in (("product", (MAX, 0)), ("sum", (1, MAX))):
            source = SOURCES["decode-digits"].read_text()
            source += f"\nfn main() -> u8 {{ if decode_digits(&[{xs[0]}, {xs[1]}]) > 0 {{ 0 }} else {{ 1 }} }}"
            result = interpret(op, source)
            if not result or result[0] != "faulted: Overflow" or not any(
                    f"in {op}::readings " in line for line in result[1:]):
                raise ValueError(f"missing decode {op} overflow: {result}")
        print("Decode Digits MIR faulted at both overflowing operations")


if __name__ == "__main__":
    main()
