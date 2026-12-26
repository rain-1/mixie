# Verify two proof graphs together

**Joint stock replay saved 35.41% CPU on new and 29.91% on proved.**
Both kernels won all six paired rounds on kbld.uk. This is a result for
already elaborated clients with overlapping imports. The specialization
experiment remains separate.

The original ten Producer7 claims use 48 modules. The expanded reference
codec's four Rattle round trips use 43. There are 36 byte-identical common
objects, totaling 3,616 checked items. Checking their union once takes 55
modules and 5,907 items, versus 9,523 items in the two sequential runs.
Both stock kernels checked all 14 public statements, with the original
signatures and zero axiom dependencies. A changed native.Bool object
was refused before publication. No cached proof verdicts are accepted.

| Kernel | Separate CPU | Joint CPU | CPU A/A gap | Wall change | Kernel peak RSS change |
| --- | ---: | ---: | ---: | ---: | ---: |
| new | 517 ms | 333 ms | 0.99% | −35.37% | +4.79% |
| proved | 708 ms | 500 ms | 0.58% | −29.96% | +3.52% |

CPU and elapsed time include assembling a fresh directory, checking input
overlaps and cleaning up. Peak RSS covers the largest verifier process in
each arm. The controller also buffers the two small sets of object files.
The timing excludes source elaboration and the separate declaration audits.
The results combine fewer item checks with one fewer process launch.
The `stock` and `staged` fields of the common reporting helper denote
separate and joint **unmodified** replay here.

[Protocol](PROTOCOL.md) · [Raw samples and reports](results.json) ·
[Implementation](joint.py) · [RIV-222](https://linear.app/river000/issue/RIV-222)

Use the [coverage setup](../coverage/README.md) with the pinned tools
and a fresh directory. From the repository root run

```sh
make -C mir check-modular-results
taskset -c 1 python3 -B mir/sol/bootstrap/modular/joint/joint.py "$PWD/out/joint"
```

## From Rattle source through both kernels

The [opt-in command](cold.py) starts in a fresh directory, rebuilds the
production MIR and interfaces and elaborates the two projects into one
private cache. After the first elaboration and again before and after the
joint audit it checks the exact set and content of compiled modules against
the separately validated graphs. Both kernels must still verify all 14
public statements with no axioms. The command stops on any discrepancy.
It uses no prior cache and changes no defaults. To run it with the
[reviewed tools and environment](../coverage/README.md), use

```sh
make -C mir verify-modular-pair
```

The command prints the new directory under `MODULAR_WORK`, including
`pair/joint.log`. It intentionally supports only this exact pair, the
pinned compiler and library, and the reviewed object identities.

In [nine cold invocations](cold.json) on kbld.uk, the median CPU costs
were 8.568 s for separate controls and 6.215 s jointly. The median of
the paired reductions was **27.37%**, with a 0.29% duplicate-control
gap. Elapsed time fell 27.40% (8.611 s vs 6.247 s). Both measures improved
in all three rounds. The paired change in maximum process RSS was −0.11%,
inside the 2.13% control variation. The largest process during the full
build can differ from the verifier measured in the replay-only experiment.

The [cold protocol](COLD.md) includes frontend work and the full stock
audits. It tests sharing in both elaboration and kernel replay. It cannot
attribute the gain exclusively to either phase. Toolchain builds and
cleanup are outside this comparison. For a fresh measurement run

```sh
taskset -c 1 python3 -B mir/sol/bootstrap/modular/joint/cold_cost.py "$PWD/out/pair-cost"
```
