# Independent review

Run `python3 modular/scale/review.py modular/scale` after the two raw
archives are available. The checker recomputes paired ratios from the
raw CPU values, applies the 10% scale gate using exact rational
arithmetic, and checks whether every non-codec wall and CPU gain exceeds
the corresponding duplicate-stock gap. Its arithmetic and row order
are independent of the primary summary and evidence validator.

Each cold scale arm creates a fresh work directory. Separate stock
checks use ten distinct elaboration caches and ten audits, while joint
stock uses a shared private cache and one audit. Cold describes the
application cache. This protocol does not flush operating-system page
caches. Wall times reflect the four-arm concurrent schedule. Each
measurement includes preparation, elaboration and the kernel invocation;
the parent accounts for child CPU. The four CPU assignments rotate
through each arm.

Each later event starts a new process and reconstructs source files with
the cumulative edits from the original five-event sequence. The
Accounting proof edit preserves both source-cache entries, the Checksum
edit invalidates Offsets, and the Bytes edit invalidates both. The
driver checks these expected hit sets. Each scale audit invokes both
kernels, checks the module summaries and final verdict, checks that
named claims and laws have no axiom dependencies, and verifies object
hashes on both sides of the audit. Reference calibration cross-checks
the stock cold object graph against the union of the separate graphs.

The independent Producer7 + FrogSpec runner records rotated timings for
two stock controls and an evaluator with an open equality law. It
compares the printed public statements and requires the combined
both-kernel verdict and zero-axiom audit rows. The independent evidence
does not include per-kernel module summaries or pre/post object
identities. The measured median CPU savings are -0.3212%, and the
measured median wall savings are -0.3191%. Neither metric meets the
repeatability condition.

The copied-object failure check passed on CPU 5. To reproduce it on
kbld.uk, source `scaleenv`, enter the integrated checkout's
`mir/sol/bootstrap` directory, and run:

```bash
scratch=$(mktemp -d "$ROOT/s8-XXXXXX")
mkdir "$scratch/cache"
cp "$ROOT/scale-ref2/separate/cold/caches/abi/native.Bool.oantt" "$scratch/cache/"
PYTHONPATH=modular/scale taskset -c 5 python3 -B - "$scratch/cache" <<'PY'
from hashlib import sha256
from pathlib import Path
import sys
import guard

cache = Path(sys.argv[1])
obj = cache / "native.Bool.oantt"
expected = {obj.name: sha256(obj.read_bytes()).hexdigest()}
guard.check(cache, expected)
with obj.open("ab") as stream:
    stream.write(b"changed")
try:
    guard.check(cache, expected)
except ValueError as exc:
    assert str(exc) == "object SHA-256 differs: 'native.Bool.oantt'"
else:
    raise AssertionError("guard accepted a changed object")
PY
```
