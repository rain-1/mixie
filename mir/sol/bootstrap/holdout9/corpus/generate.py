"""Generate independent closed AnTT expressions and cache projects."""

import hashlib
import random

VERSIONS = {
    "dependent-spines": 1,
    "beta-indices": 1,
    "delta-diamonds": 1,
    "import-invalidation": 1,
}
SPLITS = ("development", "round-1", "round-2")
REPLICATES = 4


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dependent_spines(rng, index):
    # A neutral function cannot identify spines with differently ordered arguments.
    word = [rng.randrange(2) for _ in range(10 + index)]
    index_type = "(I : Type 0) → (F : I → Type 0) → (k : I → I → I) → (x : I) → (y : I)"

    def spine(start):
        for bit in word:
            start = f"(k {'xy'[bit]} {start})"
        return start

    signature = f"{index_type} → (p : F {spine('x')}) → (q : F {spine('y')}) → F {spine('x')}"
    return "", signature, "λ I F k x y p q. p", "λ I F k x y p q. q"


def beta_indices(rng, index):
    # Independently insert redexes before comparing dependent indices.
    path = [(rng.randrange(2), rng.randrange(2)) for _ in range(10 + index)]

    def normalized(start, redexes=False):
        for orientation, bit in path:
            argument = "xy"[bit]
            step = f"(k {argument} {start})" if orientation else f"(k {start} {argument})"
            start = f"((the (I → I) (λ z. z)) {step})" if redexes else step
        return start

    telescope = "(I : Type 0) → (F : I → Type 0) → (k : I → I → I) → (x : I) → (y : I)"
    signature = f"{telescope} → (p : F {normalized('x')}) → (q : F {normalized('y')}) → F {normalized('x', True)}"
    return "", signature, "λ I F k x y p q. p", "λ I F k x y p q. q"


def delta_diamonds(rng, index):
    # Name two branches that reconverge after unfolding reducible definitions.
    signature = "(A : Type 0) → (A → A) → A → A"
    items = [f"base : {signature}\nbase = λ A f x. f x\n"]
    branches = ["base", "base"]
    for row in range(16 + index):
        hop = rng.randrange(2)
        next_branches = [f"left{row}", f"right{row}"]
        items.append(f"{next_branches[0]} : {signature}\n"
                     f"{next_branches[0]} = λ A f x. {branches[hop]} A f x\n"
                     f"{next_branches[1]} : {signature}\n"
                     f"{next_branches[1]} = λ A f x. {branches[1 - hop]} A f x\n")
        branches = next_branches
    theorem = ("(A : Type 0) → (F : A → Type 0) → (f : A → A) → (x : A) → "
               f"(p : F ({branches[0]} A f x)) → (q : F x) → F ({branches[1]} A f x)")
    return "".join(items), theorem, "λ A F f x p q. p", "λ A F f x p q. q"


def import_invalidation(rng, index):
    # Keep Use byte-identical while editing its imported module in place.
    functions = ["f", "g", "h"]
    word = [rng.choice(functions) for _ in range(16 + index)]
    ty = "(A : Type 0) → (A → A) → (A → A) → (A → A) → A → A"
    body = "x"
    for function in word:
        body = f"{function} ({body})"
    base = f"pub lift : {ty}\nlift = λ A f g h x. "
    return {
        "antt-project.json": '{"name":"holdout","src":"."}\n',
        "Lib.antt": "mod Base\nmod Use\n",
        "Base.antt": base + f"{body}\n",
        "Base.invalid": base + "A\n",
        "Use.antt": f"from holdout.Base use lift\nprobe : {ty}\nprobe = λ A f g h x. lift A f g h x\n",
    }


GENERATORS = dict(zip(VERSIONS, (dependent_spines, beta_indices, delta_diamonds, import_invalidation)))


def generate(split, seed):
    if split not in SPLITS:
        raise ValueError(f"Unknown split {split}")
    cases = {}
    for family, build in GENERATORS.items():
        for index in range(REPLICATES):
            key = f"{split}/{family}/{VERSIONS[family]}/{index}/{seed}"
            rng = random.Random(int(digest(key.encode()), 16))
            name = f"{family}-{index}"
            if family == "import-invalidation":
                cases[name] = build(rng, index)
                continue
            prefix, signature, valid, corrupted = build(rng, index)
            declaration = f"{prefix}probe : {signature}\nprobe = "
            cases[name] = {
                "good.core.antt": f"{declaration}{valid}\n",
                "bad.core.antt": f"{declaration}{corrupted}\n",
                "malformed.core.antt": f"{declaration}(\n",
            }
    return cases
