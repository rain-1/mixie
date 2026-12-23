"""Install the shared native launch proofs for the paths wrapper."""

from pathlib import Path


NATIVE = Path(__file__).resolve().parents[2] / "native"
ADAPTATIONS = {
    "Safety": (
        ("from Build.Execution use Good, answer, p",
         "from Build.Wrapper use Good, answer, p"),
        ("progress (T.chooses _ _ _ _) (suc _) bad = absurd bad",
         "progress (T.chooses _ _ _ choice) (suc n) h = (n, h choice)"),
        ("halt (at_node (choose _ _) _) _ _ bad _ = absurd bad",
         "halt (at_node (choose _ _) _) o _ _ h = absurd (none-ne-some o h)"),
        ("denied (at_node (choose _ _) _) _ _ bad _ = absurd bad",
         "denied (at_node (choose _ _) _) a _ _ h = absurd (none-ne-some a h)"),
    ),
    "Clean": (),
    "Launch": (
        ("from Build.Execution use entry, initial, p",
         "from Build.Wrapper use entry, fuel, initial, p, status"),
        ("(8, initial)", "(fuel, initial)"),
        ("exited 42", "exited status"),
    ),
    "Runs": (),
    "Exit": (
        ("from Build.Execution use status as expected",
         "from Build.Wrapper use status as expected"),
        ("from Build.EndToEnd use locals, runs",
         "from Build.Runs use locals, runs"),
    ),
}


def install(src: Path) -> None:
    modules = {}
    for name, changes in ADAPTATIONS.items():
        template = NATIVE / f"{name}.antt"
        proof = template.read_text()
        for old, new in changes:
            if proof.count(old) != 1:
                raise ValueError(f"{template}: expected exactly one occurrence of {old!r}")
            proof = proof.replace(old, new)
        modules[name] = proof

    lib = src / "Lib.antt"
    declarations = lib.read_text()
    for name, proof in modules.items():
        (src / f"{name}.antt").write_text(proof)
        declaration = f"pub mod {name}"
        if declaration not in declarations.splitlines():
            declarations += f"{declaration}\n"
    lib.write_text(declarations)
