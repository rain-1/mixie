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
measurement includes preparation, elaboration and the kernel invocation.
The parent accounts for child CPU. The four CPU assignments rotate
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
both-kernel verdict and zero-axiom audit rows. The original timed
runner recorded item counts and the combined verdict. The additional
[recheck](independent/recheck.py) ran both kernels again on every
retained cache and checked both per-kernel module summaries, all
signatures and the full logged verdict. It required identical objects
before and after each recheck. The [object keys](independent/objects.json)
agreed across six stock and three residual builds within their respective
groups. These rechecks are outside the measured interval.

The independent median CPU cost increased 0.3212% and elapsed time
increased 0.3191%. Neither metric meets the repeatability condition.

The reviewer copied a real ABI native.Bool object, verified it, appended
bytes and confirmed rejection on CPU 5. The automated test suite also
covers missing and conflicting objects. Use the live cache test in
[the instructions](README.md) to exercise real files.
