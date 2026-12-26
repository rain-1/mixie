# Producer7 successor sharing

Producer7 proves ten induction claims over the machine semantics of the
linked Rattle producer. The measured proof workload is the original
source and kernel audit. It excludes the separate symbolic executor
and source-to-MIR correspondence checks. `successors` appears in the
proofs for operation advancement and row growth. The candidate binds the
register sum once in its addition case and uses it in the overflow
guard and updated successor row.

The ten public kernel reports agreed after omitting the edited private
body from their displayed dependencies. The initial comparison included
that body and halted. The results preserve the first triplet separately.
An untimed universal equality in both stock kernels proves the
candidate addition case equal to the original expression for arbitrary
arguments, predicates, indices and memory. The bridge is separate
from the benchmark proof artifacts and has zero axiom dependencies.

The standalone export retains the binder at the intended core site.
The installed `antt check --timings` rejects native natural literals
in core text even with `--allow-native-ext nat`. The available
`antt-core` supports these literals, but exposes no per-item timing
flag. The published profile has aggregate kernel spans rather than
reduction counts for this definition. The experiment ties the change
to the original proof and emitted core, with no measured attribution
of kernel time or reductions to the addition branch.

## Results

All 18 timed observations completed with both stock kernel audits.
The median paired changes were smaller than the largest duplicate-stock
gaps for every metric. This run does not establish a performance or
memory improvement.

| Stage | Metric | Stock A median | Stock B median | Candidate median | Median paired candidate minus stock mean | Largest stock A/A gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| setup | wall ms | 2945.0 | 2865.0 | 2900.0 | -12.5 | 550.0 |
| setup | CPU ms | 2920.0 | 2845.0 | 2880.0 | -10.0 | 540.0 |
| setup | peak RSS KiB | 119048.0 | 119224.0 | 119076.0 | -52.0 | 1628.0 |
| proved | wall ms | 300.0 | 300.0 | 290.0 | -2.5 | 40.0 |
| proved | CPU ms | 290.0 | 290.0 | 285.0 | -5.0 | 30.0 |
| proved | peak RSS KiB | 28708.0 | 28678.0 | 28714.0 | 12.0 | 312.0 |

## Replay

From the repository root with the prebuilt stock tools on the path:

```sh
d=mir/sol/bootstrap/modular/replication
taskset -c 0 python3 -B "$d/run.py" > "$TMPDIR/producer-sharing.jsonl"
python3 -B "$d/summarize.py" "$TMPDIR/producer-sharing.jsonl"
taskset -c 0 python3 -B "$d/inspect_proofs.py" "$TMPDIR/producer-sharing-inspect"
```

[Protocol](PROTOCOL.md) · [Raw samples](samples.jsonl) ·
[Initial gate](initial-gate.jsonl) · [Proof and timing diagnostics](diagnostics.jsonl)

[Subsequent definition counts](../lookup/README.md) found seven successful
body reads of `successors` in the original proved-kernel replay.
