"""Independently compare emitted MIR and derive Rattle mode obligations."""
from collections import Counter
import re

from direct.build import WORK

# The pretty printer is pinned. Fail if a changed line falls outside
# this grammar. Calls preserve their destination, operands and unwind.
FUNCTION = re.compile(r"^fn ([\w:]+)\(.*?^}", re.M | re.S)
CALL = re.compile(r"        _\d+ = ([\w:]+)\((.*)\) -> .*;")
SWITCH = re.compile(r"        switchInt\((?:copy|move) _(\d+)\) -> \[0: bb(\d+), otherwise: bb(\d+)\];")
BLOCK = re.compile(r"    bb(\d+)(?: \(cleanup\))?: \{")
HEADER = """-- Generated from the two rustc MIR listings by direct/validate.py.
from Mixer.Direct use Edge, Jump, edge, forward, jump, literal
from std.Bool use false, true
from std.Path use refl

"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def project(before, after, policy):
    """Use neither the driver log nor the driver's branch selector."""
    versions = {}
    bases = {match[1]: match[0] for match in FUNCTION.finditer(before) if match[1] in policy}
    ids = {name: i for i, name in enumerate(sorted(policy))}
    for name, slot in policy.items():
        parent, leaf = name.rsplit("::", 1)
        require(f"debug eager => _{slot + 1};" in bases[name], name)
        require(f"_{slot + 1}: bool" in bases[name].splitlines()[0], name)
        for bit in (0, 1):
            versions[f"{parent}::mixie{bit}_{leaf}"] = (name, bit)
    output = {}
    for match in FUNCTION.finditer(after):
        output.setdefault(match[1], []).append(match[0])
    seen = set()
    counts = Counter()
    evidence = [HEADER]
    links = set()

    def compare(match):
        name = match[1]
        if name in versions:
            base, bit = versions[name]
            require(name not in seen, f"duplicate {name}")
            seen.add(name)
            local = policy[base]
            # rustc reserves _0 for the return place. Rattle arguments start at 0.
            ref = bases[base].replace(f"fn {base}(", f"fn {name}(", 1)
        else:
            local, bit = None, None
            ref = match[0]
        if name not in versions and "mixie" not in ref and not any(
                f" = {target}(" in ref for target in policy):
            return ref
        emitted, = output[name]
        a, b = ref.splitlines(), emitted.splitlines()
        require(len(a) == len(b), f"{name}: body size changed")
        block = None
        for old, new in zip(a, b, strict=True):
            if found := BLOCK.fullmatch(old):
                block = found[1]
            switch = SWITCH.fullmatch(old)
            call = CALL.fullmatch(old)
            site = f"{name} bb{block}"
            label = "site-" + name.replace("::", "-").replace("_", "-") + "-b" + str(block)
            if switch and local is not None and int(switch[1]) == local + 1:
                target = re.fullmatch(r"        goto -> bb(\d+);", new)
                require(target, f"{site}: expected a direct jump")
                args = f"{local} {str(bool(bit)).lower()} {switch[2]} {switch[3]} {target[1]}"
                evidence.append(f"pub {label} : Jump {args}\n{label} = jump {args} refl\n\n")
                counts["jump"] += 1
                continue
            if call and call[1] in policy:
                callee = call[1]
                pos = policy[callee]
                op = call[2].split(", ")[pos]
                if op in ("const true", "const false"):
                    src = f"literal {op.split()[1]}"
                    counts["literal"] += 1
                elif local is not None and op in (f"move _{local+1}", f"copy _{local+1}"):
                    src = f"forward {local} {str(bool(bit)).lower()}"
                    counts["forward"] += 1
                else:
                    require(old == new, f"{site}: rewrote dynamic argument")
                    continue
                actual = CALL.fullmatch(new)
                require(actual and actual[1] in versions, f"{site}: missing version")
                require(old.replace(f" = {callee}(", f" = {actual[1]}(", 1) == new,
                        f"{site}: changed call operands, destination or continuation")
                dest, mode = versions[actual[1]]
                args = f"({src}) {pos} {ids[callee]} {ids[dest]} {str(bool(mode)).lower()}"
                evidence.append(f"pub {label} : Edge {args}\n{label} = edge {args} refl refl\n\n")
                links.add((name, actual[1]))
                continue
            require(old == new, f"{site}: unexpected edit {old!r} -> {new!r}")
        return emitted

    # Ignore the pretty printer's repeated allocation hexdumps (including
    # the placeholders' panic messages). Compare all other text, even the
    # bodies outside the simple function-name grammar.
    expected = FUNCTION.sub(compare, before)
    strip = lambda text: re.sub(r"^alloc\d+ \(size: .*?^}\n\n", "", text, flags=re.M | re.S)
    require(strip(expected) == strip(after), "unexplained MIR changes")
    require(seen == set(versions), "incomplete mode pairs")
    require(counts["jump"] and counts["forward"] and counts["literal"], "no specialization")
    for mode in (0, 1):
        # The call cycle must stay specialized across the stack-checking knot.
        prefix = f"eval::mixie{mode}_"
        knot = f"knot::mixie{mode}_eval_force"
        cycle = [prefix + "normal", knot, prefix + "force", prefix + "chase", prefix + "normal"]
        require(all(edge in links for edge in zip(cycle, cycle[1:])), "broken evaluator cycle")
    return "".join(evidence).rstrip() + "\n", counts


def evidence(mir=None):
    policy = {key: int(n) for key, n in (line.split() for line in (WORK / "policy").read_text().splitlines())}
    before = (WORK / "before.mir").read_text()
    generated, counts = project(before, (WORK / "kernel.mir").read_text() if mir is None else mir, policy)
    if mir is None:
        print(f"Compared {2*len(policy)} complete bodies, {counts['jump']} jumps, "
              f"{counts['literal']} literal and {counts['forward']} forwarded calls")
    return generated


if __name__ == "__main__":
    (WORK / "DirectSites.antt").write_text(evidence())
