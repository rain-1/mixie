"""Generate closed core judgments and check them against each kernel independently."""
import itertools
import json
from pathlib import Path
import re
import subprocess
import tempfile

from test import negative, normal
from test_arena import ANTT, checked, project, vector


def kernel(path, name):
    out = subprocess.run(["antt-core", "--kernel", name, path], text=True, capture_output=True)
    log = out.stdout + out.stderr
    if out.returncode == 0:
        assert "checked: 1 item" in log and "passed" in log, log
        return True
    assert out.returncode == 1 and "TypeMismatch" in log and "choose" in log, log[:800]
    return False


def residual(name):
    code = normal("Indexed", name)
    assert re.findall(r"cond \(copy (\d+)\)", code) == ["0", "1", "1"], code
    leaves = re.findall(r"return \(constant bool ([01])\)", code)
    assert len(leaves) == 4 and "call " not in code and "load " not in code, code
    # In MIR the then branch precedes the else branch.
    return dict(zip(itertools.product((True, False), repeat=2), map(int, leaves), strict=True))


# In the test descriptions a string denotes a variable and an integer a universe.
# Emit both concrete AnTT and the nameless representation from the same tree.
def render(t, env=()):
    if isinstance(t, str):
        return t, f"(var {env.index(t)})"
    if isinstance(t, int):
        return f"(Type {t})", f"(univ {t})"
    tag, *args = t
    if tag == "pi":
        name, dom, body = args
        a, u = render(dom, env)
        b, v = render(body, (name,) + env)
        return f"(({name} : {a}) → {b})", f"(pi {u} {v})"
    if tag == "lam":
        name, body = args
        b, v = render(body, (name,) + env)
        return f"(λ {name}. {b})", f"(lam {v})"
    assert tag in ("app", "ann")
    a, u = render(args[0], env)
    b, v = render(args[1], env)
    prefix = "the " if tag == "ann" else ""
    return f"({prefix}{a} {b})", f"({tag} {u} {v})"


def closed(scope, goal, term):
    for name, ty in reversed(scope):
        goal = ("pi", name, ty, goal)
        term = ("lam", name, term)
    return render(goal), render(term)


def cases():
    family = ("pi", "j", "I", 0)
    scope = [("I", 0), ("J", 0), ("F", family), ("G", family),
             ("f", ("pi", "i", "I", ("app", "F", "i"))),
             ("x", "I"), ("y", "I"), ("z", "J")]
    compiled = {"x": residual("on-x"), "y": residual("on-y")}
    for arg, head, idx, beta in itertools.product("xyz", "FG", "xy", (False, True)):
        fn = ("ann", family, ("lam", "i", ("app", head, "i"))) if beta else head
        pair = closed(scope, ("app", fn, idx), ("app", "f", arg))
        if arg != "z" and beta:
            assert compiled[arg][head == "G", idx == "y"] == (head == "F" and arg == idx)
        yield pair, head == "F" and arg == idx, True

    # Compare both a nested index and an application with a nontrivial head.
    def indexed(c, i):
        return ("app", ("app", "H", c), ("app", "k", i))

    binary = [("I", 0), ("H", ("pi", "a", "I", family)), ("k", ("pi", "a", "I", "I")),
              ("c", "I"), ("f", ("pi", "i", "I", indexed("c", "i"))),
              ("x", "I"), ("y", "I")]
    for arg, first, last in itertools.product("xy", "cx", "xy"):
        pair = closed(binary, indexed(first, last), ("app", "f", arg))
        yield pair, first == "c" and arg == last, True

    # Source-only cases, outside the lowerer's application interface.
    identity = ("pi", "A", 0, ("pi", "x", "A", "A"))
    yield closed([], identity, ("lam", "A", ("lam", "x", "x"))), True, False
    yield closed([("p", identity)], identity, "p"), True, False
    different = ("pi", "B", 0, ("pi", "x", "B", "A"))
    yield closed([("A", 0), ("p", identity)], different, "p"), False, False
    yield closed([], 1, 0), True, False
    yield closed([], 0, 0), False, False


def build_harness(tmp, name_of_test):
    """Use Cargo's actual dependency paths, including split build directories."""
    build = checked(["cargo", "build", "--locked", "-p", "antt-proved-kernel",
                     "--message-format", "json"], cwd=ANTT)
    flags = ["rustc", "--edition=2024", "-C", "overflow-checks=yes"]
    for row in map(json.loads, build.splitlines()):
        if row["reason"] != "compiler-artifact":
            continue
        name = row["target"]["name"]
        for filename in row["filenames"]:
            if filename.endswith(".rlib"):
                flags.extend(["-L", f"dependency={Path(filename).parent}"])
                if name in ("antt_proved_kernel", "antt_proved_store"):
                    flags.extend(["--extern", f"{name}={filename}"])
    binary = tmp / name_of_test
    checked(flags + [Path(f"tests/{name_of_test}.rs").resolve(), "-o", binary], cwd=ANTT)
    return binary


def snapshots(tmp, lib):
    binary = build_harness(tmp, "closures")
    rows = list(map(json.loads, checked([binary]).splitlines()))
    assert len(rows) == 48 and sum(row[0] for row in rows) == 12
    tests = """from Mixer.Indexed use compiled, compiled-answer
from Mixer.Open use arena, check
from std.List use [], ◌∷◌
from std.Bool use true, false
from std.Option use some
from std.Path use ap, refl, sym, ◌≡◌
"""
    for i, (answer, *columns) in enumerate(rows):
        # The kernel adds x, then y. Read the choices from the exported site
        # and expected APP, independently of the order the harness printed.
        _, left, right, saved, _, _, (_, arg, _, goal) = columns
        family = right[left[goal]] - len(saved)
        idx = right[right[goal]]
        assert {family, arg, idx} <= {0, 1}
        bits = [str(x).lower() for x in (arg == 0, family == 1, idx == 0)]
        case = f"{bits[0]} ({bits[1]}, {bits[2]})"
        args = " ".join(map(vector, columns))
        tests += (f"pub snapshot{i} : check 96 (arena {args}) ≡ some {str(answer).lower()}\n"
                  f"snapshot{i} = refl\n")
        tests += (f"pub emitted{i} : check 96 (arena {args}) ≡ some (compiled {case})\n"
                  f"emitted{i} = ap some (sym (compiled-answer {case}))\n")
    lib.write_text(tests)
    checked(["antt", "check", lib])
    print(f"MIR and residuals agreed with proved-kernel inference and conversion on {len(rows)} "
          "compact and wide closure snapshots.")


def main():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled.")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        lib = project(tmp)
        snapshots(tmp, lib)
        core = tmp / "Choice.core.antt"
        tests = """from Mixer.Closure use Term, var, univ, pi, lam, app, ann
from Mixer.Families use test
from Mixer.Validate use validate
from std.Bool use Bool, true, false
from std.Option use Option, some, none
from std.Path use refl, ◌≡◌

abbrev observed : Term → Term → Option Bool
observed a t = elim (validate 128 a t) [ some c ↦ some c.answer | none ↦ none ]
"""
        total = lowered = 0
        for ((ty, a), (body, t)), expected, lower in cases():
            core.write_text(f"choose : {ty}\nchoose = {body}\n")
            results = [kernel(core, name) for name in ("proved", "new")]
            assert results == [expected, expected], (ty, body, results)
            want = "some " + str(results[0]).lower()
            tests += f"pub source{total} : test {a} {t} ≡ {want}\nsource{total} = refl\n"
            observed = want if lower else "none"
            tests += f"pub mir{total} : observed {a} {t} ≡ {observed}\nmir{total} = refl\n"
            total += 1
            lowered += lower
        lib.write_text(tests)
        checked(["antt", "check", lib])
        print(f"Both kernels agreed on {total} source judgments, {lowered} MIR replays "
              "and all eight residual cases.")
    negative("Open", "read 10 3 (copy 8)", "read 10 4 (copy 8)", "matches")
    print("AnTT refused to resolve the captured family in the caller's scope.")
    negative("Lower", "[ d, i, 0, h.next ]", "[ d, 1, 0, h.next ]", "coverage", entry="Indexed")
    print("A lowering that always chose y failed the coverage proof.")


if __name__ == "__main__":
    main()
