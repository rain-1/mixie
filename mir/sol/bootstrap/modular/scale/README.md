# Verifying ten AnTT projects together

**Joint stock verification reduced cold CPU time by 60.86%** across
four paired rounds on kbld.uk. This is the opt-in path for the ten
reviewed projects. Adding the two generated definitions cost 4.28%
more CPU over the development sequence. Keep ordinary definitions.

## Run the stock check

Use the [pinned Rattle checkout](../../../../WORKFLOW.md) alongside
Mixie and the stock AnTT binaries. From the Mixie root run

```sh
make -C mir verify-antt-scale
```

This creates a fresh directory under `out/antt-scale` and prints its
location. The full report is in `check/cold/joint-audit.log` under that
directory. Each invocation elaborates all ten roots into one empty
private cache and runs the two stock kernels, with native Nat enabled.
The check requires reviewed source content, [exact object identities](GUARD.md),
complete module and item counts and the same 24 public statements.
Every named claim must have zero axiom dependencies. A rejected proof
stops verification. No earlier kernel verdict is reused.

The target covers [ABI, Certificate, Composition, Facts and TemplateLaw5](ROOTS.md),
the original [instruction table](../../instrtable/README.md) and
[MirSem, Heap, CoreCalls and SegCert](DEEP.md). The last four share
real cross-project dependencies. [Calibration](calibrate.py) verifies
each stock project independently and requires the joint cache to equal
their exact object union. It also checks each edited or staged graph
from a clean directory before timing. A new suite needs fresh review
of sources, object identities and proof obligations.

## What changed at scale

The separate builds checked **686 module instances and 52,111 items**.
Their union had **177 modules and 11,563 items**. The repeated checks
of imports account for the difference. One shared cache and one dual
audit reduce work in both elaboration and kernel replay.

| Cold check | Separate stock | Joint stock | Paired change |
| --- | ---: | ---: | ---: |
| CPU | 51.38 s | 20.22 s | −60.86% |
| Audit CPU within that total | 10.45 s | 5.96 s | −42.89% |
| Elapsed | 52.05 s | 20.55 s | −60.84% |
| Peak process RSS | 390 MiB | 402 MiB | +3.15% |

Joint stock won all four CPU comparisons. The median relative gap between
duplicate joint controls was 0.56%. The columns show medians. Changes
are medians of ratios computed **within** rounds. Cold means a fresh
application cache. OS page caches were left intact. Four concurrent,
CPU-pinned arms rotated across cores. Elapsed time is specific to this
schedule. RSS is the largest process peak recorded by GNU time.

## RIV-217 retest

The [generated arm](STAGE.md) specializes byte parsing and checksum
offsets. Its graph has 180 modules and 11,635 items. In addition to
checking the same 24 public statements it checks the four module laws
and the two open codec substitution laws. Each step runs a new process
and the full dual-kernel audit. The original source edits are cumulative.

| Event | Generated sources reused | CPU change vs joint stock | Stock A/A gap |
| --- | --- | ---: | ---: |
| Cold | Neither | +5.12% | 0.56% |
| Restart | Both | +0.80% | 0.22% |
| Proof edit | Both | +0.50% | 0.48% |
| Checksum edit | Take | +5.52% | 0.76% |
| Common byte dependency edit | Neither | +7.93% | 0.12% |
| **Complete sequence** | | **+4.28%** | **0.41%** |

Median CPU for the full sequence rose from 55.75 s to 58.14 s.
Audit CPU fell 5.04%. Across paired rounds this saved a median 1.49 s,
while all work outside the audit added 3.87 s. That remainder includes
generation, source and object checks, linking and elaboration. The
measurement cannot assign the extra cost to any one component.
Peak process RSS rose 4.96% and elapsed time rose 4.47%.

The [independent Producer7 and FrogSpec test](independent/README.md)
checked 147 modules, 19 unchanged original claims and an extra open law
for the candidate. Median CPU rose 0.32%, inside a 1.29% control gap.
Read counts guided the choice of evaluator but cannot prove CPU hotness.
Neither the required 10% net saving nor repeatability outside the codec
was demonstrated. The most useful performance question now is where
those extra 3.87 seconds go during the development loop.

## Review and reproduction

* [Frozen protocol](PROTOCOL.md) · [Raw rows](results/trace.jsonl) ·
  [Paired report](results/summary.json) · [Object and source pins](pins.json)
* [Independent review](REVIEW.md) · [Archive checks](EVIDENCE.md) ·
  [RIV-224](https://linear.app/river000/issue/RIV-224) ·
  [RIV-217](https://linear.app/river000/issue/RIV-217)

The offline check recomputes results. It cannot grant a kernel verdict.
The live test also checks the generated table and verifies the ten stock
roots. For timing, allow CPUs 0, 1, 2 and 4 and about 4 GiB of scratch.

```sh
make -C mir check-scale-results
make -C mir test-antt-scale
make -C mir bench-antt-scale
```

To rebuild the calibration from the pinned checkout and compare its
identity, choose an unused directory. The final command exercises
the object guard on real compiled modules.

```sh
d=mir/sol/bootstrap/modular/scale
work="$PWD/out/scale-calibration"
python3 -B "$d/calibrate.py" "$work"
cmp "$work/pins.json" "$d/pins.json"
GUARD_REAL_CACHE="$work/stock-cold/cache" make -C mir check-scale-results
```
