"""Generate a small proof DAG of the six wrapper constants via Pascal's law."""
from math import comb


def counts(points):
    lines = ["from Mixer.DPGrid use C, law, border",
             "from std.Bool use false",
             "from std.Path use refl, ◌≡◌, ◌∙◌, ap",
             "from Prim.Native.Nat use ℕ, suc, ◌+◌", "",
             "step : (x y a b : ℕ) → C false x (suc y) ≡ a → C false (suc x) y ≡ b →",
             "    C false (suc x) (suc y) ≡ a + b",
             "step x y a b u v = law false x y ∙ ap (λ n. n + C false (suc x) y) u ∙ ap (λ n. a + n) v"]
    seen = set()

    def prove(x, y):
        key = f"cell-{x}-{y}"
        if key not in seen:
            if x == 0:
                proof = "refl"
            elif y == 0:
                proof = f"border false {x}"
            else:
                north = prove(x - 1, y)
                west = prove(x, y - 1)
                a, b = comb(x + y - 1, x - 1), comb(x + y - 1, x)
                proof = f"step {x-1} {y-1} {a} {b} {north} {west}"
            lines.extend(["", f"{key} : C false {x} {y} ≡ {comb(x+y, x)}", f"{key} = {proof}"])
            seen.add(key)
        return key

    for i, (x, y) in enumerate(points):
        key = prove(x, y)
        lines.extend(["", f"pub point{i} : C false {x} {y} ≡ {comb(x+y, x)}", f"point{i} = {key}"])
    return "\n".join(lines) + "\n"
