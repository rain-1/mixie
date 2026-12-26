"""Plan whole recursive-group variants inside an explicit specialization boundary."""
from collections import Counter
from dataclasses import dataclass

Facts = tuple[tuple[str, str], ...]
Group = tuple[str, ...]
Key = tuple[Group, Facts]


@dataclass(frozen=True)
class Definition:
    calls: tuple[str, ...] = ()
    size: int = 0
    effect: str = "pure"
    opaque: bool = False
    general_size: int | None = None


def recursive_groups(definitions: dict[str, Definition]) -> dict[str, Group]:
    """Compute SCCs in the approved call graph. Imports are opaque by default."""
    edges = {
        name: tuple(callee for callee in definition.calls
                    if callee in definitions and not definitions[callee].opaque)
        for name, definition in definitions.items() if not definition.opaque
    }
    index = {}
    low = {}
    stack = []
    active = set()
    groups = {}

    def visit(name):
        index[name] = low[name] = len(index)
        stack.append(name)
        active.add(name)
        for callee in edges[name]:
            if callee not in index:
                visit(callee)
                low[name] = min(low[name], low[callee])
            elif callee in active:
                low[name] = min(low[name], index[callee])
        if low[name] == index[name]:
            members = []
            while True:
                member = stack.pop()
                active.remove(member)
                members.append(member)
                if member == name:
                    break
            group = tuple(sorted(members))
            groups.update((member, group) for member in group)

    for name in sorted(edges):
        if name not in index:
            visit(name)
    return groups


class Planner:
    def __init__(self, definitions: dict[str, Definition], budget: int):
        if budget < 0 or any(d.size < 0 or
                             (d.general_size is not None and d.general_size < 0)
                             for d in definitions.values()):
            raise ValueError("budget and variant sizes must be nonnegative")
        self.definitions = dict(definitions)
        self.groups = recursive_groups(definitions)
        self.budget = budget
        self.bytes = 0
        self.variants: dict[Key, int] = {}
        self.counts = Counter()

    def request(self, name: str, facts: Facts) -> str:
        """Return specialized, general, or stock; only committed bytes count."""
        group = self.groups.get(name)
        unique = dict(facts)
        conflict = len(unique) != len(set(facts))
        candidates = []
        if not conflict and unique:
            candidates.append(("specialized", tuple(sorted(unique.items()))))
        candidates.append(("general", ()))
        if group is not None:
            for outcome, normalized in candidates:
                staged: dict[Key, int] = {}
                if self._stage(group, normalized, staged):
                    self.variants.update(staged)
                    self.bytes += sum(staged.values())
                    self.counts[outcome] += 1
                    return outcome
        self.counts["stock"] += 1
        return "stock"

    def _stage(self, group: Group, facts: Facts, staged: dict[Key, int]) -> bool:
        key = (group, facts)
        if key in self.variants or key in staged:
            return True
        definitions = [self.definitions[name] for name in group]
        sizes = [d.size if facts else d.general_size for d in definitions]
        if any(d.effect != "pure" for d in definitions) or None in sizes:
            return False
        size = sum(sizes)
        if size + self.bytes + sum(staged.values()) > self.budget:
            return False
        # Reserve before walking calls, so back edges and diamonds reuse it.
        staged[key] = size
        return all(self._stage(self.groups[callee], facts, staged)
                   for definition in definitions for callee in definition.calls
                   if callee in self.groups)


def choose(sizes: dict[str, int], budget: int) -> list[str]:
    """Choose checked whole-module variants in stable Take, Offsets order."""
    definitions = {
        "FastTake.packed-region": Definition(("FastTake.batch", "FastTake.consume")),
        "FastTake.consume": Definition(("InstrTable.Bytes.bind", "parser argument")),
        "FastTake.batch": Definition(
            ("FastTake.batch", "FastTake.prepend-block", "InstrTable.Bytes.take"),
            sizes.get("Take", 0)),
        "FastTake.prepend-block": Definition(),
        "FastOffsets.full-blocks": Definition(
            ("FastOffsets.walk", "FastOffsets.start", "InstrTable.Bytes.length",
             "InstrTable.Bytes.to-le", "InstrTable.Checksum.finish")),
        "FastOffsets.start": Definition(("InstrTable.Checksum.checksum-state",)),
        "FastOffsets.walk": Definition(
            ("FastOffsets.walk", "InstrTable.Checksum.mix", "InstrTable.Checksum.lanes"),
            sizes.get("Offsets", 0)),
        "Wire.packed": Definition(("FastTake.packed-region",), opaque=True),
        "Unit.decode-value": Definition(("FastTake.packed-region",), opaque=True),
        "Unit.expect": Definition(("FastTake.batch",), opaque=True),
        "Unit.item": Definition(("FastTake.batch",), opaque=True),
        "Unit.sections": Definition(("FastTake.batch",), opaque=True),
        "Unit.open-section": Definition(("FastOffsets.full-blocks",), opaque=True),
        "Unit.seal": Definition(("FastOffsets.full-blocks",), opaque=True),
    }
    planner = Planner(definitions, budget)
    candidates = (
        ("Take", "FastTake.packed-region", (("batch-width", "8"),)),
        ("Offsets", "FastOffsets.full-blocks", (("block-width", "32"),)),
    )
    return [name for name, entry, facts in candidates
            if name in sizes and planner.request(entry, facts) == "specialized"]
