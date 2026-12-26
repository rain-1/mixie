"""Re-audit every retained independent cache, outside the timed interval."""
import json
from pathlib import Path
import sys

from run import HERE, PRODUCER_CLAIMS, FROG_CLAIMS, LAW, ARMS
sys.path.insert(0, str(HERE.parent))
from workload import items, objects, key, signatures, digest, guard, command, require


def recheck(work):
    evidence = json.loads((HERE / "evidence.json").read_text())
    reference = json.loads((work / "statements.json").read_text())
    require(len(reference) == 19 and digest(work / "statements.json") ==
            evidence["original_statements_sha256"], "changed public obligations")
    identities = {}
    for index in range(3):
        for arm in ARMS:
            path = work / f"{index}-{arm}"
            cache = path / "cache"
            receipt = evidence["arms"][path.name]
            staged = arm == "residual"
            mode = "residual" if staged else "stock"
            require(digest(path / "src/Lib.antt") == receipt["source_sha256"], "changed source")
            files = objects(cache)
            require(len(files) == 147 and identities.setdefault(mode, key(files)) == key(files),
                    "independent objects changed across arms")
            guard.check(cache, files)
            claims = PRODUCER_CLAIMS + FROG_CLAIMS + ((LAW,) if staged else ())
            flags = [opt for claim in claims for opt in ("--show", claim)]
            result = command("antt-core", "--allow-native-ext", "char,nat,string",
                             "--kernel", "both", "-j", "1", *flags, cache)
            guard.check(cache, files)
            log = path / "audit.log"
            require(result.stdout == log.read_text(), "different original replay")
            require(items(result.stdout, 147) == (10386 if staged else 10383), "changed item count")
            reports = [s for s in result.stdout.splitlines() if s.startswith("-- it rests on ")]
            require(len(reports) == receipt["audited_claims"] == len(claims) and
                    all(s.endswith("; axioms: none") for s in reports), "missing or conditional proof")
            expected = dict(reference)
            if staged:
                expected[LAW] = evidence["residual_law"]
            require(signatures(log, claims) == expected, "different public statement")
    require(identities["stock"] != identities["residual"], "candidate absent")
    print(json.dumps(identities, indent=2, sort_keys=True))


if __name__ == "__main__":
    recheck(Path(sys.argv[1]).resolve())
