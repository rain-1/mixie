# Live proved-kernel profile

Run on Linux from the Mixie root. The build needs the sibling
[AnTT checkout and toolchain](../../../WORKFLOW.md) with its Cargo
dependencies already cached. Choose a fresh work directory for each build.

```sh
python3 -B mir/sol/bootstrap/live/build.py --work-dir out/live2
TMPDIR="$PWD/out/live2/tmp" python3 -B mir/sol/bootstrap/live/check.py \
  --work-dir out/live2 > out/live2/samples.jsonl
```

The first command builds the stock and instrumented `antt-core` release
binaries from the same disposable source copy. The probes add thread-local
counters and monotonic timers at function entry. Each span subtracts its
nested timed spans, including recursive instances of the same operation.
The standalone CLI flushes the checking thread's tallies on successful
exit. Any threads that finish normally print theirs on teardown, and the
driver sums the results. The diagnostic
binary is a modified version of the implementation of the proved kernel.
The upstream soundness proof covers the stock implementation.

The second command uses only the [D1 tuning manifest](../corpus/README.md).
The default workloads are the expanded optimizer's self-application and
the Strides production proof plus typed verdict. It verifies all artifact
digests, keeps the manifest's claims, extension/axiom settings and budgets,
and selects the proved kernel with one worker. It checks the passing
verdict, checked-item count and named axiom-free claims, then compares
complete judgment output across arms with probe lines removed. Use
`--artifact-map` for relocated caches and `--workload` to choose another
tuning artifact.

Each trial interleaves two copies of the unchanged binary (A/A) with a
profiled run. The order alternates across trials. The unchanged binary's
wall time includes startup, input reads, decoding, admission and claim
output. Its paired differences show how much this experiment's wall time
varies on the host. The instrumented timing includes clock reads, counter
updates, changes in code generation and TLS access. A parent's exclusive
time can include instrumentation around a child. OS scheduling, file-cache
state and CPU frequency can vary. In particular, the relative time of a
fast function such as local lookup is sensitive to probe overhead.

| Probe | Measurement |
| --- | --- |
| `normal.*` | `eval::normal`. The eager flag distinguishes head normalization from opening without unfolding. |
| `conversion*` | `conv::eq` and `conv::eq_opened`, including recursive calls. |
| `lookup.*` | `env::lookup`, grouped by local or captured base and whether the selected index within that region is zero. |
| `literal.*` | `check::infer_literal` and `load::literal`. Literal-related work reached by other entry points remains charged to its enclosing span. |
| `reduce.*`, `head.*`, `operation.*` | Recursive evaluator work, partitioned by the actual values of `eager` and `strict`. |

Boolean counts are dynamic frequencies over these inputs. At entry
`opened` and `whnf` already pass constant modes to the inlined `normal`
wrapper. By contrast, the recursive `knot` edges carry mode arguments and
can join callers with different modes. Aggregate counts give a workload
mix. Demonstrating a static call-site specialization also requires tracing
the mode across those edges.

The compact D1 control suite also exercises each build's acceptance,
type-error, parse-error and resource-limit outcomes:

```sh
for checker in stock profiled; do
  TMPDIR="$PWD/out/live2/tmp" python3 -B mir/sol/bootstrap/corpus/replay.py \
    --checker "$PWD/out/live2/$checker" --workload direct-checker
done
```

## Candidate and cost model

The first target for graph inspection is the mode carried by
`knot::eval_force` into `eval::force` and through the inlined
`chase`/`reduce` path. A single eager variant retains the generic path
and adds a second entry where the caller already knows the mode.
Fully splitting both modes adds two versions if the generic entry stays,
or one net version if every caller can use a dedicated entry. Dispatching
at a call site without a known mode preserves a runtime branch.

GNU `nm -S --radix=d --demangle out/live2/stock` reports 3,555 bytes
for `eval::force`, 8,342 for `eval::reduce_other`, 7,574 for
`eval::head` and 4,233 for `eval::operation`. The two named knot
wrappers add 93 bytes. Duplicating those stock symbols verbatim
would add about 23 KiB. This is a scale estimate for cloning a
region before branch pruning. It excludes adjoining inlined call
sites and any change in compiler inlining, so measure text size
when evaluating a concrete variant.

The reported wall share divides exclusive probe time by instrumented
process wall time. Removing an entire span's exclusive work would save at
most that share within this diagnostic timing model. A mode specialization
can only remove some of that work. The probe effects keep this estimate
from serving as a bound for production replay. The maximum stock A/A
difference divided by candidate call count gives a separate break-even
estimate in nanoseconds per call. This models uniform savings at every
counted call. Savings on a subset of those calls need to be larger.

## Local observation

The [raw samples](samples.jsonl) record the rebuilt stock and diagnostic
binary fingerprints, replay arguments, artifact digests, judgment
fingerprints and per-mode counts. The rebuilt stock binary was used for
A/A. It reproduced the D1 acceptance and refusal categories and its
artifact judgments matched the instrumented build.

| Workload | Checked items | Stock median | Stock range | A/A median difference | A/A max difference | Diagnostic median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Self-application | 15,320 | 5.145 s | 4.478–5.428 s | 220 ms | 258 ms | 8.032 s |
| Strides | 58,235 | 7.029 s | 5.248–9.058 s | 1,827 ms | 3,810 ms | 9.607 s |

| Operation | Self-application calls | Diagnostic wall share | Strides calls | Diagnostic wall share |
| --- | ---: | ---: | ---: | ---: |
| Reduction | 5,379,746 | 37.6% | 3,396,286 | 15.2% |
| Normalization | 15,941,285 | 8.5% | 13,057,812 | 5.2% |
| Lexical lookup | 26,518,210 | 8.2% | 43,189,502 | 10.3% |
| Conversion | 1,730,772 | 5.6% | 4,629,014 | 11.1% |
| Native operation evaluation | 269,044 | 0.6% | 190,046 | 0.3% |
| Head evaluation | 195,101 | 0.3% | 201,950 | 0.3% |
| Literal checking and loading | 257,954 | 0.2% | 279,352 | 0.3% |

On self-application, eager reduction accounts for 4,796,790 calls (89.2% of reductions) and
35.9% of diagnostic wall time. Eager normalization occurs on 85.0% of
normalization calls. Lexical lookup chooses a local value on 76.7% of
calls, and the index within the chosen region is zero on 35.1% of all
lookups. The count alone gives no reason to prioritize local lookup
over eager reduction. On Strides, eager reduction falls to 1,769,890
calls (52.1% of reductions) and 11.2% of diagnostic wall time. Eager
normalization accounts for 53.8% of its normalization calls, and local
lookup accounts for 58.8% of its lookups. The population of mode values
differs substantially across the workloads.

For eager reduction, matching the maximum A/A variation would require
saving about 54 ns per eager call. A hypothetical 10 ns saving on every
eager call would yield 48 ms on self-application, around 0.9% of stock
process wall time. On Strides it would yield 18 ms, around 0.25% of stock
wall time. All of the instrumented eager reduction time on Strides is
smaller than the maximum stock A/A difference.
Use the eager force/reduce path for the typed graph control. The current
measurements give a no-go for a mode-only production specialization.
They leave open optimizations that eliminate substantial reduction work
per call.
