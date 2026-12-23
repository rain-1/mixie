"""Read the pinned production kernel's quotation and lower scalar recursion."""
import importlib.util
import json
import subprocess
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "mir/mvp"))
import backend
import bootstrap
import reflect
import stack
from compile import recheck, function_table
from frontend import need

spec = importlib.util.spec_from_file_location("inputs", HERE.parent / "next/inputs/check.py")
inputs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inputs)
WORD = ("int", "u64")


def definition(listing, name):
    lines = re.findall(rf'^"{re.escape(name)}" = (.+)$', listing, re.M)
    need(len(set(lines)) == 1, f"expected one definition of {name}")
    return lines[0]


def quoted(listing, crate, name):
    record = definition(listing, f"Rattle-{crate}-crate-src.{name}")
    code = definition(listing, f"Quoted-{crate}.code")
    entries = re.findall(r'record \{0 = \\nat (\d+); 1 = "(Quoted-' + crate + r'\.function-\d+)"\}', code)
    matches = [ident for ident, fn in entries if definition(listing, fn) == record]
    need(len(matches) == 1, "named source function missing or ambiguous in verdict")
    return matches[0], record


def parse(text):
    text = re.sub(r'"RattleLanguage.Syntax\.(\w+)"', r'\1', text)
    text = re.sub(r'"RattleGenerated.Terms\.(cons|nil)" \{0\} (Ty|Operand|GenericArg)', r'\1', text)
    text = text.replace("\\nat ", "")

    def convert(item):
        match item:
            case "nil":
                return []
            case ("cons", head, tail):
                return [convert(head), *convert(tail)]
            case tuple():
                return tuple(map(convert, item))
            case _:
                return item
    return convert(backend.decode(f"({text}) ∷ []")[0])


def schedule(statements, first):
    split = first
    while split and statements[split - 1][0] != "cond":
        split -= 1
    guards = statements[:split]
    result = guards.copy()
    slots = {"1": "1", "2": "2"}
    shared = {}
    definitions = {}
    for stmt in statements[split:-1]:
        definitions[stmt[1]] = stmt
        if stmt[0] == "assign" and stmt[2][1] == ("sub", "wrapping"):
            rhs = stmt[2]
            need(rhs[3] in [("copy", "1"), ("copy", "2")] and rhs[4][0] == "constant",
                 "expected a direct parameter shift")
            if rhs not in shared:
                shared[rhs] = str(5 + len(shared))
                result.append(("assign", shared[rhs], rhs))
            slots[stmt[1]] = shared[rhs]

    def visit(value):
        if value[0] == "constant":
            return value
        key = value[1]
        if key not in slots:
            stmt = definitions[key]
            if stmt[0] == "call":
                args = [("copy", "0"), *map(visit, stmt[3][1:])]
                emitted = ("call", None, stmt[2], args)
            else:
                op, mode, ty, x, y = stmt[2]
                need(mode == ("add", "wrapping"), "expected a sum")
                emitted = ("assign", None, (op, mode, ty, visit(x), visit(y)))
            slots[key] = str(5 + len(result) - len(guards))
            result.append((emitted[0], slots[key], *emitted[2:]))
        return ("copy", slots[key])

    value = visit(statements[-1][1])
    need(definitions.keys() <= slots.keys(), "unused definition")
    return [*result, ("return", value)], 5 + len(result) - len(guards)


def rolling_candidate(statements):
    """Match only the two known seed vectors and exact sums of recursive calls."""
    for name, seeds in (("climbing", (1, 1)), ("strides", (1, 1, 2))):
        guards = []
        for n, value in enumerate(seeds):
            test = ("binary", "eq", WORD, ("copy", "1"), ("constant", WORD, str(n)))
            arm = ("seq", ("return", ("constant", WORD, str(value))), "skip")
            guards.extend([("assign", "3", test), ("cond", ("copy", "3"), arm, "skip")])
        if len(statements) != 5 * len(seeds) or statements[:len(guards)] != guards:
            continue
        shifts, sums = {}, {}
        for stmt in statements[len(guards):-1]:
            match stmt:
                case ("assign", dst, ("binary", ("sub", "wrapping"), _,
                                      ("copy", "1"), ("constant", _, k))):
                    shifts[dst] = int(k)
                case ("call", dst, ("function", "0", "[]"),
                      [("copy", "0"), ("copy", arg), ("constant", _, "0")]) if arg in shifts:
                    sums[dst] = [shifts[arg]]
                case ("assign", dst, ("binary", ("add", "wrapping"), _,
                                      ("copy", a), ("copy", b))) if a in sums and b in sums:
                    sums[dst] = sums[a] + sums[b]
                case _:
                    return None
        match statements[-1]:
            case ("return", ("copy", end)) if end in sums:
                if sorted(sums[end]) == list(range(1, len(seeds) + 1)):
                    return name
    return None


def lower(ident, record):
    """Only straight-line strict u64 arithmetic and early-return guards."""
    prefix = ('record {generics = record {parameter_count = \\nat 0; terms = '
              '"RattleGenerated.Terms.nil" {0} "RattleLanguage.Syntax.Term"}; parameters = ')
    need(record.startswith(prefix) and record.endswith("}"), "unexpected function header")
    params, rest = record[len(prefix):-1].split("; result = ")
    result, rest = rest.split("; variables = ")
    variables, body = rest.split("; body = ")
    params, variables, body = parse(params), parse(variables), parse(body)
    need(params in ([WORD], [WORD, WORD]) and parse(result) == WORD, "unsupported signature")
    arity = len(params)
    types = params + variables
    locals_ = {str(i): str(i + 1) for i in range(arity)}
    next_slot = 5
    statements = []

    def operand(x):
        match x:
            case ("copy", i):
                return ("copy", locals_[i])
            case ("constant", ("int", "u64"), n) if n.isdecimal():
                return x
        raise ValueError(f"unsupported operand {x}")

    while body != "skip":
        match body:
            case ("seq", ("assign", flag, ("binary", "eq", ("int", "u64"), a, b)),
                  ("seq", ("cond", ("copy", test), ("seq", ("return", v), "skip"), "skip"), tail)):
                need(flag == test and types[int(flag)] == "bool", "invalid guard")
                statements.extend([("assign", "3", ("binary", "eq", WORD, operand(a), operand(b))),
                                   ("cond", ("copy", "3"), ("seq", ("return", operand(v)), "skip"), "skip")])
                body = tail
                continue
            case ("seq", ("return", v), "skip"):
                statements.append(("return", operand(v)))
                break
            case ("seq", ("assign", dst, ("binary", (op, "strict"), ("int", "u64"), a, b)), tail) if op in ("add", "sub"):
                stmt = ("assign", str(next_slot), ("binary", (op, "wrapping"), WORD, operand(a), operand(b)))
            case ("seq", ("call", dst, ("function", target, []), args), tail):
                need(target == ident and len(args) == arity, "unexpected call")
                actuals = [("copy", "0"), *map(operand, args)]
                if arity == 1:
                    actuals.append(("constant", WORD, "0"))
                stmt = ("call", str(next_slot), ("function", "0", "[]"), actuals)
            case _:
                raise ValueError(f"unsupported production block {body}")
        need(types[int(dst)] == WORD and dst not in locals_, "expected single-definition word local")
        locals_[dst] = str(next_slot)
        next_slot += 1
        statements.append(stmt)
        body = tail
    need(statements and statements[-1][0] == "return", "missing final return")
    candidate = rolling_candidate(statements) if arity == 1 else None
    if candidate:
        wrong = ("seq", ("return", ("constant", WORD, "0")), "skip")
        altered = [statements[0], ("cond", ("copy", "3"), wrong, "skip"), *statements[2:]]
        need(rolling_candidate(altered) is None, "selector accepted incorrect seed")
    if arity == 2:
        first = next(i for i, stmt in enumerate(statements) if stmt[0] == "call")
        # The verified grid is pure. Share identical argument calculations
        # and emit the addition tree in dependency order.
        statements, next_slot = schedule(statements, first)
    tree = "skip"
    for index in reversed(range(len(statements))):
        stmt = statements[index]
        # The true arm returns immediately. Keep the remaining statements
        # on the only continuing path so DP.collect retains parameter facts.
        if stmt[0] == "cond":
            arm = stmt[2]
            stmt = ("cond", stmt[1], "skip" if index == 1 else arm, tree)
            # ReflectCheck.last requires a final return outside the guard.
            tree = arm if index == 1 else "skip"
        tree = ("seq", stmt, tree)
    count = next_slot - 5
    return f"[ make {count} {backend.term(tree)} ]\n", candidate


def probe(name, work, record, expression, env):
    """Check direct recovery and separately survey the DP proposer and installer."""
    params, rest = record.split("; parameters = ")[1].split("; result = ")
    variables, body = rest.split("; variables = ")[1][:-1].split("; body = ")
    signature = backend.term(parse(params))
    layout = backend.term(parse(variables)).replace("bool", "Ty.bool")
    actual = backend.term(parse(body)).replace("[  ]", "[]")
    code = stack.PRE + f"""
from RattleLanguage.Syntax use non_null, usize, u32, unit
use Mixer.DPLaw as Law
use Mixer.DPGrid as Grid
use Mixer.DP as DP
use Mixer.DPInstall as Install
use Mixer.TenInputs as T
abbrev emitted : Function
emitted = record {{
    generics = record {{ parameter_count = 0; terms = [] }};
    parameters = {signature}; result = int u64;
    variables = {layout}; body = {actual} }}

pub direct-declined : Front.recover [ emitted ] ≡ none
direct-declined = refl

abbrev adapted : List Function
adapted = {expression}

pub ready : T.Ready adapted
ready = record {{ program = T.program adapted; parsed = refl; valid = refl; fed = refl; exact = refl }}

pub guarded : Install.accepted adapted ≡ {"true" if name == "delannoy" else "std.Bool.false"}
guarded = refl

abbrev pub plans : List Body
plans = map (λ f. f.body) (DP.propose adapted)

abbrev pub layouts : List ℕ
layouts = map (λ p. p.0) (T.program (DP.propose adapted))
"""
    if name == "delannoy":
        code += """
pub selected : Install.optimize adapted ready ≡ DP.propose adapted
selected = Install.selected adapted ready guarded

pub installed-grid : Install.Contract (Install.grid true) adapted (Install.optimize adapted ready)
installed-grid = rw selected (Law.grid true)
"""
    else:
        code += """
pub unchanged : Install.optimize adapted ready ≡ adapted
unchanged = Install.fallback adapted ready guarded
"""
    lib = reflect.prepare(work / "probe", code, env)
    raw = reflect.normal(lib, "plans", env)
    trees = [] if raw.strip() == "[]" else backend.decode(raw)
    if trees:
        need(name == "delannoy", "unvalidated DP candidate")
        with lib.open("a") as out:
            out.write("""
pub proposed : DP.propose adapted ≡ Grid.table true
proposed = refl
""")
        reflect.check(lib, env)
        sizes = [(int(n), None) for n in backend.decode(reflect.normal(lib, "layouts", env))]
        with lib.open("a") as out:
            out.write(function_table(sizes, trees))
            out.write("pub exported : Install.optimize adapted ready ≡ output\nexported = selected\n")
        reflect.check(lib, env)
        return bootstrap.native(work / "probe", sizes, trees)
    return None


def experiment(name, listing, work, vectors, env):
    ident, record = quoted(listing, name + "_source", name)
    expression, candidate = lower(ident, record)
    need(candidate == (None if name == "delannoy" else name), "unexpected recurrence")
    if candidate:
        subprocess.run([sys.executable, "-B", HERE / "rolling/check.py", candidate], check=True)
    work.mkdir(parents=True, exist_ok=True)
    source = work / (name + ".mir")
    source.write_text(expression)
    (work / "source-function.txt").write_text(record + "\n")
    proposal = probe(name, work, record, expression, env)
    artifacts = ROOT / "out/stack"
    importer = inputs.native_entry(artifacts / "importer/mixie.so")
    analyzer = inputs.native_entry(artifacts / "analyzer/mixie.so")
    result = inputs.replay(work, source, importer, analyzer, env, 3, None)
    probe_name = json.loads((work / "probe/antt-project.json").read_text())["name"]
    claims = ["direct-declined", "ready", "guarded"]
    claims += ["installed-grid", "exported"] if proposal else ["unchanged"]
    recheck(env["ANTT_CACHE_DIR"], [work / "residual"], extra=("correct-layout", "exported"),
            include=[probe_name + "." + claim for claim in claims],
            axiom_free=True, step_limit="400000000000")
    residual = inputs.native_entry(work / "residual/mixie.so")
    for args, expected in vectors:
        x, y = (*args, 0)[:2]
        for kind, fn in (("Mixie", residual), ("DP proposal", proposal)):
            if fn is None:
                continue
            memory = (bootstrap.Word * 65536)()
            actual = fn(memory, x, y)
            need(actual == expected and not any(memory), f"{kind} {name}{args} produced {actual}, expected {expected}")
    print(f"{name}: {len(vectors)} checks passed. Direct recovery declined. "
          f"Guarded DP: {'installed' if proposal else 'declined'}.", flush=True)
    return {"challenge": name, "function_id": ident, "cases": len(vectors),
            "rolling_candidate": candidate, "words": len(result), "dp_installed": bool(proposal)}
