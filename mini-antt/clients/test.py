"""Exercise the same public observations on the stock and staged paths."""
from pathlib import Path
import tempfile
from unittest.mock import patch

import laws
import workload


def replay(work, mode, store, *, wrong=False):
    claims, report, answers = workload.prepare_work(work, mode, store, wrong=wrong)
    cache = work / "cache"
    run = laws.command(cache, "antt", "check", "-j", "1", work / "src", status=int(wrong))
    if wrong:
        diagnostic = run.stdout + run.stderr
        if "TypeMismatch: in `sample-0-0`" not in diagnostic or "Chunk.antt" not in diagnostic:
            raise ValueError(f"unexpected {mode} rejection\n{diagnostic[-1800:]}")
    else:
        audit = laws.audit(cache, claims)
        (laws.OUT / f"{mode}-client-audit.txt").write_text(audit)
    return claims, report, answers


def test(root):
    store = root / "artifacts"
    stock, _, answers = replay(root / "stock", "stock", store)
    staged, report, observed = replay(root / "staged", "staged", store)
    if len(stock) != 48 or staged != laws.CLAIMS + stock or observed != answers:
        raise ValueError("stock and staged workloads disagree")
    if len(report) != 4 or any(r["status"] != "miss" for r in report.values()):
        raise ValueError("expected a cold staged build")
    print("PASS 48 shared proof statements and four decoder laws, both kernels, no axioms")
    for mode in ("stock", "staged"):
        _, report, _ = replay(root / f"bad-{mode}", mode, store, wrong=True)
        if mode == "staged" and (len(report) != 4 or any(r["status"] != "hit" for r in report.values())):
            raise ValueError("expected all artifacts to survive into the second process")
    print("PASS wrong byte result refused on both paths, including a warm module cache")

    # A missing optional runtime can fall back before proof generation. A
    # subsequent stock rejection must propagate rather than be retried.
    with patch.object(workload, "build", side_effect=OSError("runtime unavailable")):
        recovered, status, recovered_answers = replay(root / "fallback", "auto", store)
        if (recovered != stock or recovered_answers != answers or
                status != {"fallback": "runtime unavailable"}):
            raise ValueError("missing stock recovery")
        replay(root / "bad-fallback", "auto", store, wrong=True)
    print("PASS stock recovery preserves acceptance and rejection")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=laws.OUT) as directory:
        test(Path(directory))
