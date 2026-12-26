"""Build disposable antt-core variants. Never put a candidate on PATH."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
from time import perf_counter

from plan import (HERE, compile_dispatch, dispatch, hot_paths, interpreter, pack, require,
                  rewrite, select, sources, stage, trace_rows)
from residual import (CHECK, byte_equations, byte_loop, equations, expose, recover,
                      recover_bytes, standalone)
from graph import unpack

FIXTURE = (HERE / "Train.antt").read_text() + CHECK
CARGO = ["cargo", "build", "--release", "--offline", "--locked"]
JUDGE = Path("kernels/judge/src")


def digest(path):
    if path.is_dir():
        modules = sorted(path.glob("*.oantt"))
        require(any(p.name == "Trial.oantt" for p in modules), "missing trial module")
        return sha256("".join(f"{p.name} {digest(p)}\n" for p in modules).encode()).hexdigest()
    return sha256(path.read_bytes()).hexdigest()


def run(args, *, status=0, **kwargs):
    r = subprocess.run(args, text=True, capture_output=True, **kwargs)
    if r.returncode != status:
        raise RuntimeError(f"{args} returned {r.returncode}, expected {status}\n"
                           f"{r.stdout[-1500:]}\n{r.stderr[-1800:]}")
    return r


def clone(source, work):
    sources(source / JUDGE)
    dest = work / "antt"
    dest.mkdir()
    for name in ("Cargo.toml", "Cargo.lock", "rust-toolchain.toml"):
        shutil.copyfile(source / name, dest / name)
    # Copy the workspace members, following the upstream third_party links.
    for name in ("crates", "kernels", "tools/agda2antt"):
        shutil.copytree(source / name, dest / name, symlinks=(name == "tools/agda2antt"),
                        ignore=shutil.ignore_patterns("target"))
    return dest


def build(dest, name, rust):
    (dest / JUDGE / "run.rs").write_text(rust)
    start = perf_counter()
    build_log = run([*CARGO, "-p", "antt-core"], cwd=dest)
    binary = dest.parent / name
    binary.with_suffix(".build.log").write_text(build_log.stderr)
    shutil.copy2(dest.parent / "target/release/antt-core", binary)
    print(f"built {name} in {perf_counter() - start:.1f}s", flush=True)
    return binary


def project(root, src):
    (root / "src").mkdir(parents=True)
    (root / "antt-project.json").write_text(json.dumps(
        {"name": "Trial", "native-extensions": ["nat"]}))
    source = root / "src/Lib.antt"
    source.write_text(src)
    env = dict(os.environ, ANTT_CACHE_DIR=str(root / "cache"))
    return source, env


def modules(work, name, src, *, reject=False):
    """Keep the original InstrTable package and mounts. Check the client folder."""
    root = work / name
    source, env = project(root, src)
    base = HERE.parent / "instrtable"
    deps = json.loads((base / "antt-project.json").read_text())["mounts"]
    mounts = {n: str((base / m).resolve()) for n, m in deps.items()}
    mounts["InstrTable"] = str(base)
    config = root / "antt-project.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "mounts": mounts}))
    r = run(["antt", "check", source.parent], env=env, status=int(reject))
    if reject:
        require("byte-law" in r.stdout + r.stderr and "BoundaryMismatch" in r.stdout + r.stderr,
                "wrong byte-law rejection")
        return
    cache = root / "cache"
    require((cache / "Trial.oantt").is_file(), "client was never checked")
    return cache


def round_trip(work, name, width, x):
    imports = "from Prim.Native.Nat use ℕ\nfrom InstrTable.Bytes use to-le, value-le\n"
    return modules(work, name, imports + CHECK +
                   claim("probe", f"value-le (to-le {width} {x})", x % (256 ** width)))


def core(work, name, src):
    """Elaborate with stock antt. Give the evaluator core terms, never verdicts."""
    root = work / name
    source, env = project(root, src)
    run(["antt", "check", source.parent], env=env)
    printed = run(["antt", "print", source], env=env).stdout
    path = root / f"{name}.core.antt"
    path.write_text(printed)
    return path


def sample(work, name, definition, n, x):
    """Ask the existing compiler for a training example, with no host evaluator."""
    expr = f"walk {n} {x}"
    source, env = project(work / f"{name}-sample", definition +
                          f"\nabbrev pub mixie-sample : ℕ\nmixie-sample = {expr}\n")
    answer = run(["antt", "nf", source, "mixie-sample"], env=env).stdout.strip()
    require(answer.isdecimal(), "expected a numeral from antt nf")
    return core(work, name, definition + claim("probe", expr, answer))


def check(binary, path, *, kernel="new", limit=50_000_000, status=0):
    args = [binary, "--kernel", kernel, "--allow-native-ext", "nat", "-j", "1",
            "--step-limit", str(limit), path]
    r = run(args, status=status)
    if not status:
        require(r.stdout.rstrip().endswith("passed"), "no final verdict")
    return r


def walk(n, x):
    for _ in range(n):
        x = (x * 17 + 3) % 65521
    return x


def claim(name, expr, y):
    return f"\npub {name} : check ({expr}) {y}\n{name} = λ _. {y}\n"


def comparison(work, files, name, path, expected=0, limit=50_000_000):
    results = [check(b, path, status=expected, limit=limit) for b in files]
    baseline, traced, audit, fast = results
    # Compare every observed dispatch, including continuations after side exits.
    before, after = list(trace_rows(traced.stderr)), list(trace_rows(audit.stderr))
    require(before == after, f"{name}: VM traces differ")
    for result in results:
        diagnostic = "".join(line for line in result.stderr.splitlines(keepends=True)
                             if not line.startswith(("FAST ", "MIXIE ")))
        require((baseline.stdout, baseline.stderr) == (result.stdout, diagnostic),
                f"{name}: mismatching judgments or diagnostics")
    if expected == 1:
        require("BoundaryMismatch" in baseline.stderr, "wrong refusal reason")
    if expected == 3:
        diagnostic = baseline.stdout + baseline.stderr
        require("Trial.probe" in diagnostic and "stopped at the step limit" in diagnostic,
                "limit missed the target")
    count = sum(line.startswith("FAST ") for line in audit.stderr.splitlines())
    require(count <= len(before), "invalid dispatch count")
    print(f"{name}: status {expected}, {count}/{len(before)} guarded steps, identical trace", flush=True)
    (work / f"{name}.audit").write_text(audit.stderr)
    return dict(status=expected, specialized=count, total=len(before), core=digest(path),
                trace=sha256(json.dumps(before).encode()).hexdigest())


def controls(arms, paths, proof):
    def refused(f, label):
        try:
            f()
        except ValueError:
            print("rejected", label)
            return
        raise AssertionError(f"accepted {label}")

    image = interpreter(arms)
    header = paths[0][0]
    packet = unpack((proof / f"{header}.bin").read_bytes())
    refused(lambda: select(image, header ^ (1 << 16), packet, arms), "changed header")
    # Skip the seal, variant header and static slots. After the two bound
    # constants the guard must still compare the live input to the header.
    cursor = 4 + packet[1] + 5 + len(image.static)
    guard = cursor + 8
    require(packet[guard:guard + 5] == [3, 3, 3, 0, 2], "guard location changed")
    unconditional = packet.copy()
    unconditional[guard + 3] = 2
    refused(lambda: select(image, header, unconditional, arms), "always-true guard")
    # Change an actual jump in the residual, without changing its source.
    while packet[cursor] != 6:
        cursor += 2 + packet[cursor + 1]
    packet[cursor + 2] += 1
    refused(lambda: select(image, header, packet, arms), "redirected dispatch")
    refused(lambda: select(image, 255, packet, arms), "unknown opcode")


def audit_law(work, label, laws, name):
    proof = run(["antt-core", "--allow-native-ext", "nat", "--kernel", "both",
                 "--show", name, laws]).stdout
    rests = [line for line in proof.splitlines() if line.startswith("-- it rests on ")]
    require(len(rests) == 1 and rests[0].endswith("; axioms: none") and
            proof.rstrip().endswith("passed"), "loop proof audit failed")
    (work / f"{label}-proof.log").write_text(proof)


def compile_native(dest, ops, rust):
    crate = dest / "kernels/judge"
    lib = crate / "src/lib.rs"
    original = lib.read_text()
    example = crate / "examples" / "mixie.rs"
    example.parent.mkdir(exist_ok=True)
    example.write_text(rust)
    try:
        lib.write_text(original + expose(ops))
        run([*CARGO, "-p", "antt-judge", "--example", "mixie"], cwd=dest)
    finally:
        lib.write_text(original)
    binary = dest.parent / "target/release/examples/mixie"
    return binary, example


def publish(work, label, example, binary, ops, laws, test, cases):
    out = work / f"{label}-native"
    shutil.copy2(example, out.with_suffix(".rs"))
    shutil.copy2(binary, out)
    return dict(operations=ops, laws=digest(laws), answers=len(cases), checks=digest(test),
                binary=digest(out), rust_source=digest(out.with_suffix(".rs")))


def encode_bytes(work, dest, log, handlers):
    radix = recover_bytes(log, handlers)
    laws = modules(work, "byte-laws", byte_equations(radix))
    audit_law(work, "byte", laws, "Trial.byte-law")
    modules(work, "byte-stale", byte_equations(radix ^ 1), reject=True)
    ops = [("MOD", radix), ("DIV", radix)]
    binary, example = compile_native(dest, ops, byte_loop(radix))
    cases = [(w, v) for w in (0, 1, 2, 4, 8, 19) for v in (0, 255, 16909060, 2**63 - 1)]
    outputs = run([binary], input="".join(f"{w} {v}\n" for w, v in cases)).stdout.splitlines()
    require(len(outputs) == len(cases), "missing byte answers")
    src = byte_equations(radix)
    for i, ((w, v), answer) in enumerate(zip(cases, outputs)):
        data = bytes.fromhex(answer)
        require(len(data) == w, "wrong byte length")
        items = "".join(f"{b} ∷ " for b in data) + "[]"
        src += (f"\npub example-{i} : equal (to-le {w} {v}) ({items})\n"
                f"example-{i} = λ _. {items}\n")
    checked = modules(work, "byte-answers", src)
    check("antt-core", checked, kernel="both")
    require(run([binary], input=f"4097 0\n1 {2**63}\n").stdout == "fallback\nfallback\n",
            "byte bounds")
    print(f"byte: {len(cases)} native lists checked against InstrTable.Bytes.to-le")
    return publish(work, "byte", example, binary, ops, laws, checked, cases)


def executable(work, dest, label, definition, training, handlers, paths, *, overflow=False):
    """Generate an independent CLI, outside both stock and candidate kernels."""
    ops = recover(training, paths, handlers)
    print(label, "recovered", ops, flush=True)
    laws = core(work, label + "-laws", definition + equations(ops))
    audit_law(work, label, laws, "Trial.loop-law")
    # A stale operand must break the recurrence equation, even with no test inputs.
    bad = ((ops[0][0], ops[0][1] ^ 1), *ops[1:])
    stale, env = project(work / (label + "-stale"), definition + equations(bad))
    refused = run(["antt", "check", stale.parent], env=env, status=1)
    require("BoundaryMismatch: in `step-law`" in refused.stdout + refused.stderr,
            "unexpected refusal for stale operand")
    binary, example = compile_native(dest, ops, standalone(ops))
    cases = [(n, x) for n in (0, 1, 2, 31, 769, 2048) for x in (0, 1, 255, 0x123456789)]
    outputs = run([binary], input="".join(f"{n} {x}\n" for n, x in cases)).stdout.splitlines()
    require(len(outputs) == len(cases) and all(v.isdecimal() for v in outputs), "incomplete residual")
    # No oracle in the generated executable. The two stock kernels must accept
    # the native answers as equations against the original AnTT definition.
    checks = "".join(claim(f"case-{i}", f"walk {n} {x}", answer)
                     for i, ((n, x), answer) in enumerate(zip(cases, outputs)))
    test = core(work, label + "-answers", definition + checks)
    check("antt-core", test, kernel="both")
    wide = run([binary], input=f"0 {2**63-1}\n1 {2**63}\n1000001 0\n-1 0\n0 0 0\n").stdout.splitlines()
    require(wide == [str(2**63-1)] + ["fallback"] * 4, "residual bounds")
    if overflow:
        require(run([binary], input=f"1 {2**63-1}\n").stdout == "fallback\n", "overflow")
    print(f"{label}: {len(cases)} native answers passed both kernels, stale step refused, bounds OK")
    return publish(work, label, example, binary, ops, laws, test, cases)


def experiment(work, dest, program=None):
    src = sources(dest / JUDGE)
    arms = dispatch(src)
    compiler = compile_dispatch(arms)
    (work / "compiler.bin").write_bytes(pack(compiler))
    compiler_hash = digest(work / "compiler.bin")
    require(compiler_hash == "cbdceb595181adf67825d75a817312b44cefcc46a9bebbe92b3db027d682a789",
            "unexpected dispatch compiler")
    print("frozen compiler", compiler_hash, flush=True)
    if program is not None:
        definition = program.read_text() + CHECK
        probe = sample(work, "train", definition, 500, 123)
        check("antt-core", probe, kernel="both")
        traced = build(dest, "traced", rewrite(src["run"], [], {}, True))
        (dest / JUDGE / "run.rs").write_text(src["run"])
        log = check(traced, probe).stderr
        paths = hot_paths([log], arms)
        handlers = stage(compiler, paths, arms, work / "dispatch")
        result = executable(work, dest, "program", definition, log, handlers, paths)
        result.update(compiler=compiler_hash, core=digest(probe), paths=paths)
        (work / "report.json").write_text(json.dumps(result, indent=2) + "\n")
        print("PASS", work / "program-native")
        return
    stock = build(dest, "stock", src["run"])
    traced = build(dest, "traced", rewrite(src["run"], [], {}, True))
    original = core(work, "train", FIXTURE + claim("probe", "walk 500 123", walk(500, 123)))
    byte = round_trip(work, "bytes", 512, 16909060)
    logs = [check(traced, p).stderr for p in (original, byte)]
    paths = hot_paths(logs, arms, threshold=64)
    proof = work / "dispatch"
    handlers = stage(compiler, paths, arms, proof)
    controls(arms, paths, proof)
    audit = build(dest, "audit", rewrite(src["run"], paths, handlers, True))
    fast = build(dest, "candidate", rewrite(src["run"], paths, handlers))
    binaries = (stock, traced, audit, fast)
    results = {}
    manifest = dict(compiler=compiler_hash, paths=paths, handlers=handlers,
                    binaries={b.name: digest(b) for b in binaries}, runs=results,
                    rust=run(["rustc", "-V"], cwd=dest).stdout.strip())
    # No tuning after this point. In particular the second program changes
    # instruction order, not just a seed or a literal.
    second = (HERE / "Second.antt").read_text() + CHECK
    other = sample(work, "other", second, 600, 55)
    fresh = core(work, "new", FIXTURE + claim("probe", "walk 2048 987654", walk(2048, 987654)))
    # Force the wide-natural slow path, also using a different constant pool.
    wide = core(work, "wide", FIXTURE + claim("probe", f"walk 900 {2**80}", walk(900, 2**80)))
    fresh_bytes = round_trip(work, "more", 300, 2**64 - 1)
    cold = core(work, "cold", FIXTURE + claim("probe", "walk 0 2", 2))
    for p in (original, byte, fresh, fresh_bytes, wide, other, cold):
        check("antt-core", p, kernel="both")
        name = p.parent.name
        results[name] = comparison(work, binaries, name, p)
        if p != cold:
            require(results[name]["specialized"] > 0, f"{name}: no coverage")
    require(results["cold"]["specialized"] == 0, "cold fixture should stay generic")
    false = work / "wrong.core.antt"
    value = walk(500, 123)
    false.write_text(original.read_text().replace(f"\\nat {value}", f"\\nat {value+1}"))
    for kernel in ("new", "proved"):
        check("antt-core", false, kernel=kernel, status=1)
    results["false"] = comparison(work, binaries, "false", false, 1)
    results["limit"] = comparison(work, binaries, "limit", original, 3, 400)
    require(min(results[k]["specialized"] for k in ("false", "limit")) > 0, "cold negative test")
    # Use the same frozen dispatch compiler for a previously unseen program.
    (dest / JUDGE / "run.rs").write_text(src["run"])
    manifest["first"] = executable(work, dest, "first", FIXTURE, logs[0], handlers, paths,
                                   overflow=True)
    manifest["byte"] = encode_bytes(work, dest, logs[1], handlers)
    log = check(traced, other).stderr
    next_paths = hot_paths([log], arms)
    manifest["second_paths"] = next_paths
    next_handlers = stage(compiler, next_paths, arms, work / "second-dispatch")
    manifest["second"] = executable(work, dest, "second", second, log, next_handlers, next_paths,
                                    overflow=True)
    require(manifest["first"]["operations"] != manifest["second"]["operations"], "no new program")
    (work / "report.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("PASS", work / "report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="new directory outside the AnTT tree")
    parser.add_argument("--antt", type=Path, default=HERE.parents[4] / "rattle/antt")
    parser.add_argument("--program", type=Path, help="compile a standalone numeric walk definition")
    args = parser.parse_args()
    work = args.work.resolve()
    require(not work.is_relative_to(args.antt.resolve()), "work must be outside AnTT")
    work.mkdir(parents=True)
    os.environ.update(CARGO_TARGET_DIR=str(work / "target"), CARGO_PROFILE_RELEASE_LTO="off",
                      CARGO_PROFILE_RELEASE_CODEGEN_UNITS="16", ANTT_CACHE_DIR=str(work / "front-cache"))
    experiment(work, clone(args.antt.resolve(), work), args.program)


if __name__ == "__main__":
    main()
