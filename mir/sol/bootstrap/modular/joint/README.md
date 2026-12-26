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
