"""Generate, freeze and independently replay both Futamura projections."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from backend import BASE, HERE, OUT, ROOT, Graph, Store, apply, build, native, pack
from compile import COMPILER
from reference import Program, evaluate
import runner
from stage_validator import validate


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def reject(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("altered closure accepted")


def check_closure(words, source, operand):
    validate(words, source, operand)
    graph = Graph(words[3:3+len(source)])
    require(graph.folds and graph.pruned, "no static control removed")
    return dict(words=len(words), tests=graph.folds, dead=graph.pruned)


def target_checks(words, image, program):
    decoded = runner.decode(words)
    require(not decoded.static and decoded.request.program == image and
            decoded.request.bindings == tuple(enumerate(program)), "substituted target")
    code = decoded.variants[0].program.code
    live, todo = set(), [0]
    while todo:
        pc = todo.pop()
        if pc in live:
            continue
        live.add(pc)
        op, *args = code[pc]
        if op == "jump":
            todo.append(args[0])
        elif op == "branch":
            todo.extend(args[1:])
        elif op not in ("return", "refuse"):
            todo.append(pc + 1)
    jumps = sum(image.code[pc][0] == "branch" and code[pc][0] == "jump" for pc in live)
    require(jumps > 0, "client dispatch unchanged")
    return decoded, jumps, sum(code[pc][0] == "branch" for pc in live)


def clients(store, name, cases):
    image = Program.from_words(store.get(name))
    targets = {}
    counts = {}
    for program, args, initial, read, write, expected in cases():
        key = tuple(program)
        if key not in targets:
            prefix = f"{name}_{len(targets)}"
            p = prefix + "_program"
            store.put(p, program)
            # Independent direct, second and third paths. Only the argument
            # vector goes to each frozen compiler.
            first = native(store.get(name), store.get(p))
            store.put(prefix+"_first", first, ("s", name, p))
            for stage in ("second", "third"):
                compiler = name + "_" + stage
                target = apply(store.get(compiler), store.get(p))
                store.put(prefix+"_"+stage, target, (compiler, p))
                require(store.get(prefix+"_"+stage) == first, "different emitted words")
            linked, jumps, branches = target_checks(store.get(prefix+"_third"), image, program)
            targets[key] = (linked, jumps, branches)
        linked = targets[key][0]
        original, residual = initial.copy(), initial.copy()
        source_result = evaluate(image, key, args, original, read, write, steps=1000)
        compiled_result = runner.evaluate(linked, (), args, residual, read, write, steps=1000)
        require((source_result, original) == (compiled_result, residual) == expected,
                f"{name} result or memory mismatch: {args}")
        status = compiled_result.code.name
        counts[status] = counts.get(status, 0) + 1
        if status != "OK":
            require(initial == residual, "failed execution modified memory")
    require(len(targets) >= 2 and counts.get("OK") and len(counts) > 1, "insufficient cases")
    dynamic = sum(t[2] for t in targets.values())
    require(dynamic > 0, "no live dynamic branches")
    return dict(programs=len(targets), cases=counts, jumps=sum(t[1] for t in targets.values()),
                dynamic=dynamic)


def main():
    s = build()
    root = Path(tempfile.mkdtemp(prefix="run-", dir=OUT))
    store = Store(root)
    store.put("s", s)
    generator = native(store.get("s"), store.get("s"))
    stats = {"generator": check_closure(generator, s, s)}
    store.put("cogen", generator, ("s", "s"))
    for name in ("s", "cogen"):
        (OUT / f"{name}.bin").write_bytes(pack(store.get(name)))
    print("Frozen cogen", stats["generator"], flush=True)

    # These imports construct the interpreters only after cogen is on disk.
    sys.path[:0] = [str(BASE / p) for p in ("first", "stackvm")]
    import interpreter
    import vm
    for name, image in (("acc", interpreter.INTERPRETER), ("stack", vm.INTERPRETER)):
        store.put(name, image.to_words())
        operand = store.get(name)
        via_generator = apply(store.get("cogen"), operand)
        stats[name] = check_closure(via_generator, s, operand)
        store.put(name+"_third", via_generator, ("cogen", name))
        direct = native(store.get("s"), operand)
        check_closure(direct, s, operand)
        store.put(name+"_second", direct, ("s", "s", name))
        require(store.get(name+"_second") == store.get(name+"_third"), "compiler mismatch")
        print("Frozen", name, stats[name], flush=True)

    reject(lambda: validate(store.get("stack_third"), s, store.get("acc")))
    reject(lambda: validate(store.get("acc_third")[:-1], s, store.get("acc")))
    changed = generator.copy()
    changed[9 + 4 * stats["generator"]["tests"][0] + 2] += 1
    reject(lambda: validate(changed, s, s))
    changed = store.get("stack_third")
    changed[-1] += 1
    reject(lambda: validate(changed, s, store.get("stack")))

    # Held-out client modules do not take part in building either compiler.
    import acc_cases
    import stack_cases
    for name, suite in (("acc", acc_cases), ("stack", stack_cases)):
        stats[name].update(clients(store, name, suite.cases))
    store.seal()
    reader = Store(root)
    require(reader.get("cogen") == generator, "readback")
    stats["sha256"] = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in (
        ("manifest", root/"manifest.json"), ("driver", OUT/"driver"),
        ("compiler", COMPILER), ("cogen", root/"cogen"), ("s", root/"s"))}
    sources = [*HERE.glob("*.rt"), *HERE.glob("*.py"), HERE/"build.sh",
               *(BASE / f for f in ("bta/analysis.rt", "emitter/emit.rt", "emitter/rewrite.rt",
                                     "template/template.rt",
                                     "selfapply/optimizer.rt", "first/interpreter.py", "stackvm/vm.py",
                                     "selfapply/compile.py", "selfapply/graph.py", "lowering/machine.py",
                                     "stagecheck/stage_validator.py", "freeze/freeze_store.py",
                                     "validation/validator.py", "residual/runner.py",
                                     "semantics/reference.py", "linked/importer.py", "linked/schema.py"))]
    stats["sources"] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sources}
    stats["mir_version"] = (OUT/"projection.mir").read_bytes().split(b"\n", 1)[0].decode()
    stats["limits"] = dict(output=32768, work=65536, fuel=1000000, execution_steps=1000)
    (root/"results.json").write_text(json.dumps(stats, indent=2, sort_keys=True)+"\n")
    (OUT/"latest.txt").write_text(root.name+"\n")
    print("Verified", root, stats["sha256"]["manifest"], flush=True)


if __name__ == "__main__":
    main()
