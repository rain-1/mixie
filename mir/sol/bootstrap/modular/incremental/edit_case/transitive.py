"""Add a theorem to MirSem and compare a warm rebuild with a clean replay."""
import argparse
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import live
from verify import require


def exercise(seed, work):
    work.mkdir(parents=True)
    source = work / "inputs"
    for name in live.v.PROJECTS:
        shutil.copytree(live.BASE / name / "src", source / name / "src")
        shutil.copyfile(live.BASE / name / "antt-project.json", source / name / "antt-project.json")
    store = work / "state"
    shutil.copytree(seed, store)
    before = {p.name for p in store.rglob("objects/*")}
    theorem = source / "mirsem/src/Determinism.antt"
    with theorem.open("a") as out:
        print("\npub budget-refl : (n : ℕ) → n ≡ n\nbudget-refl n = refl", file=out)
    warm = live.run(source, work / "warm", store)
    require(before == {p.name for p in store.rglob("objects/*")}, "new object escaped into store")
    clean = live.run(source, work / "clean", work / "empty")
    require(warm["roots"] == warm["affected"] == ["mirsem", "heap", "corecalls", "segcert"],
            "incomplete transitive invalidation")
    require(warm["restored"] > 0 and clean["restored"] == 0 and len(clean["roots"]) == 10,
            "wrong test setup")
    require(warm["items"] > 11563, "new theorem missing from replay")
    for field in ("objects", "sources", "kernels", "statements", "claims", "items", "affected"):
        require(warm[field] == clean[field], f"warm/clean disagreement on {field}")
    return dict(warm=warm, clean=clean)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("seed", type=Path)
    cli.add_argument("work", type=Path)
    args = cli.parse_args()
    print(json.dumps(exercise(args.seed.resolve(), args.work.resolve()), indent=2, sort_keys=True))
