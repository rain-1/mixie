# Non-codec evaluator result

Residualizing the environment-bound Producer7 evaluator did not deliver a
repeatable gain on the joint Producer7 and FrogSpec verification workload.
Across three rotated rounds, median elapsed and process-tree CPU costs each
increased 0.32% against the within-round mean of two identical stock arms.
The median duplicate-stock gaps were 1.39% elapsed and 1.29% CPU.

| Round | Stock A / B wall | Residual wall | Wall savings | CPU savings |
| --- | ---: | ---: | ---: | ---: |
| 1 | 8.47 / 8.75 s | 9.49 s | −10.22% | −9.19% |
| 2 | 9.42 / 9.38 s | 9.43 s | −0.32% | −0.32% |
| 3 | 9.31 / 9.44 s | 9.36 s | +0.16% | +0.21% |

Each arm assembled and elaborated both real proof projects in one fresh
cache, then audited 147 modules with both stock kernels. The stock graph
had 10,383 checked items and the residual graph had 10,386. In all nine
arms, all 19 original public statements matched byte for byte and had
zero axioms. The residual evaluator law also had zero axioms. It covers
arbitrary opcode, environment, continuation and machine state. The
original Producer7 source matches the committed definition-read profile.

The measurement includes generating the residual and checking its law.
It measures the end-to-end cold joint graph. The prior body reads selected
a reduction to test and cannot attribute measured costs to that reduction.
The gate requiring a repeatable gain on an independent non-codec workload
therefore remains unmet.

[Protocol](PROTOCOL.md) · [Raw samples](samples.jsonl) ·
[Audit evidence](evidence.json)

From the repository root on kbld.uk with the pinned stock AnTT tools on
PATH, run against a fresh path.

```sh
work=$(mktemp -d)
taskset -c 3 python3 -B mir/sol/bootstrap/modular/scale/independent/run.py "$work/arms"
```

For a second, untimed check, keep the same working directory and run

```sh
d=mir/sol/bootstrap/modular/scale/independent
python3 -B "$d/recheck.py" "$work/arms" > "$work/objects.json"
cmp "$work/objects.json" "$d/objects.json"
```

This replays every retained cache, compares each verdict to its timed
log and checks the stable [object identities](objects.json). The script
expects the same pinned source and toolchain used for the measurement.
