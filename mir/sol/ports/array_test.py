"""Cross-check the seven new slice ports and check Decode Digits overflow across backends."""
from pathlib import Path
import resource
import signal
import subprocess
import tempfile

from check import SOURCES, compiler_path, original, prepare_core, run

MAX = 2**64 - 1
PAIR_LIMIT = MAX // 10
CASES = {
    "stair-cost": [(7, 1), (2, 8, 1), (MAX, 0)],
    "take-ends-of-pair": [(3, 5), (1, 2, 9), (MAX, 1)],
    "segment-products": [(1, 2), (3, 0, 4), (MAX, 0)],
    "pair-or-pay": [(9, 2), (2, 9), (7, 7), (0, MAX)],
    "broken-bridge": [(1,), (2,), (0, 1), (1, 0), (0, 1, 0), (0, 0, 0)],
    "tilings-with-holes": [(1,), (0, 0), (0, 1), (1, 0), (2, 2), (0, 0, 1, 0, 0)],
    "decode-digits": [(0, 1), (1, 0), (2, 6), (2, 7), (2, 0), (3, 0), (1, 0, 1)],
}


def disable_core_dumps():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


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

        decode_source = SOURCES["decode-digits"].read_text()

        def check_decode(crate, body, aborts=False):
            source = decode_source + f"\nfn main() -> u8 {{\n{body}\n}}\n"
            result = interpret(crate, source)
            expected = "aborted: UserAbort" if aborts else "returned 0"
            if not result or result[0] != expected:
                raise ValueError(f"{crate} MIR expected {expected}: {result}")
            src = work / f"{crate}.rt"
            expected_exit = -signal.SIGILL if aborts else 0
            for opts in ([], ["-O3"]):
                exe = src.with_suffix(".elf")
                run(compiler, "build", "--unproved", "--library-crates", "core", *opts,
                    "--crate-name", crate, "--output", exe, f"core={core}", f"{crate}={src},core")
                result = subprocess.run([exe], timeout=30, preexec_fn=disable_core_dumps)
                if result.returncode != expected_exit:
                    opt = " ".join(opts) or "default"
                    raise ValueError(f"{crate} native ({opt}) expected {expected_exit}, "
                                     f"got {result.returncode}")

        for crate, call in (
            ("decode_product_overflow", f"decode_digits(&[{PAIR_LIMIT + 1}, 0])"),
            ("decode_pair_sum_overflow", f"decode_digits(&[{PAIR_LIMIT}, {MAX % 10 + 1}])"),
            ("decode_max_product_overflow", f"decode_digits(&[{MAX}, 0])"),
            ("decode_max_pair_sum_overflow", f"decode_digits(&[1, {MAX}])"),
            # Counting enough readings to overflow through the recursive entry point
            # would take impractically long. Exercise its shared checked add directly.
            ("decode_count_overflow", f"decode_checked_add({MAX}u64, 1u64)"),
        ):
            check_decode(crate, f"    if {call} == 0u64 {{ 0 }} else {{ 1 }}", aborts=True)

        check_decode("decode_limits", f"""
    if decode_digits(&[{PAIR_LIMIT}, 1]) != 1u64 {{ return 1; }}
    if decode_digits(&[{PAIR_LIMIT}, {MAX % 10}]) != 1u64 {{ return 2; }}
    if decode_digits(&[0, {MAX}]) != 0u64 {{ return 3; }}
    if decode_digits(&[{MAX}]) != 1u64 {{ return 4; }}
    if decode_digits(&[0, {MAX}, 0]) != 0u64 {{ return 5; }}
    if decode_checked_add({MAX - 1}u64, 1u64) != {MAX}u64 {{ return 6; }}
    0
""")
        print("Decode Digits bounds and overflow passed in MIR and native (default and -O3)")


if __name__ == "__main__":
    main()
