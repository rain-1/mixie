# Keep the first reduction value in a local

[The live profile](../live/README.md) attributed 35.9% of diagnostic
self-application wall time to eager reduction and 11.2% on Strides. The
proved evaluator holds a pooled scratch vector throughout each
`force`, even when `chase` stops after one call to `reduce`. The
[candidate](waiting.patch) keeps the first pending memo write's key in the
`force` parameter. It acquires a scratch vector only when the reduction
stays in the same context and continues from an uncached result. This
changes work in both modes. A one-step completion avoids a pool take,
one vector push, and a pool return. Longer chains still use the pool and
pay for the extra conditional checks, so the benchmark measures their
combined cost.

Each reduction keeps its original work tick. If that first tick cuts
the trial short, the original queue is empty and the candidate's final
cut check prevents the corresponding write. If a later tick cuts the
trial short, both implementations discard the pending memo writes.
Successful evaluations retain the same first key and subsequent keys,
write them in the same order, and use the same context and memo kind.
The reduction rules, context-narrowing path, and nested evaluations are
unchanged. The scratch pool holds emptyable storage and its contents do
not participate in checking judgments. The source-level invariant and
replay checks cover this change experimentally. The candidate has not
been incorporated into the upstream kernel proof.

## Reproduce

Run from the Mixie root on Linux with the sibling AnTT checkout and
its cached Cargo dependencies. Use a fresh work directory each time.
Replace CPU 5 with an available CPU on your host.

```sh
python3 -B mir/sol/bootstrap/speed/build-waiting.py --work-dir out/speed3
export TMPDIR="$PWD/out/speed3/tmp"
for binary in stock waiting; do
  taskset -c 5 python3 -B mir/sol/bootstrap/corpus/replay.py \
    --checker "$PWD/out/speed3/$binary"
done
taskset -c 5 python3 -B mir/sol/bootstrap/speed/check-waiting.py \
  --work-dir out/speed3 > out/speed3/waiting-samples.jsonl
size out/speed3/stock out/speed3/waiting
```

The timing driver interleaves stock twice with the candidate, rotates
position across three trials, and checks matching full judgment
fingerprints and named axiom-free claims. It uses the two workloads from
the live profile, their frozen input digests, and one proved-kernel
worker. The paired saving subtracts candidate time from the mean of the
two stock times in each trial. The controls exercise acceptance, type
errors, parse errors and resource refusals. The holdout is reserved.

## Local run

The stock and candidate binaries each matched all 98 compact tuning
judgments, with 49 per kernel. Per kernel, this covered 12 acceptances,
27 type errors, 5 parse errors and 5 resource-limit refusals. GNU
`size` reported 5,679,141 text bytes for stock and 5,679,461 for the
candidate, an increase of 320 bytes. The `eval::force` symbol grew from
3,555 to 3,838 bytes.

| Workload | Items | Stock median | Candidate median | Paired median saving | Largest stock A/A gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| Self-application | 15,320 | 5.363 s | 5.234 s | 0.501 s | 2.625 s |
| Strides | 58,235 | 17.536 s | 26.851 s | −8.304 s | 6.569 s |

All 18 timed runs matched the archived stock [live judgment
fingerprints](../live/samples.jsonl) for their workload. Self-application
had positive paired savings in all three trials, each smaller than the
largest A/A gap. Strides was slower in all three trials. The 8.551–30.236 s
stock range on Strides and the high shared-host load during the run
limit causal attribution. The [raw samples](waiting-samples.jsonl) give
no basis for promoting this patch.

The archived samples identify the original three-line-context patch.
The committed diff uses one line of context to avoid blank context lines.
Applying it with zero fuzz reproduced the measured `eval.rs` byte for byte
(SHA-256 `b987c41c93ef00c6f8107953669c162ddfa7e5b6ed94a42cfd3c336bd94c8100`).
