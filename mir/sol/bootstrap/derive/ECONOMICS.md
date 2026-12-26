# Replay economics

From `mir/sol/bootstrap`, run:

```sh
python3 derive/economics.py RESULTS_DIRECTORY > economics.json
python3 -m unittest discover -s derive -p test_economics.py
```

Use the completed output from `derive/trials.py`, including `run.json`,
`manifest.json`, and both kernel JSONL logs. The command exits with an
error for incomplete paired measurements or missing or duplicate rounds.

The JSON groups results by graph and kernel. Each variant reports median
stock and candidate CPU, wall time and peak RSS, paired absolute and
fractional savings, stock noise and round wins. A positive saving favors
the candidate. Within each round, stock is the mean S of the two stock
readings A and A′. With candidate reading C, paired savings are S − C
and (S − C) / S. Stock noise is the median of |A − A′| / S across rounds.

Generated recovery is the ratio of generated to hand median fractional
CPU savings. It is evaluated only when the hand median strictly exceeds
stock noise. The screen also requires generated savings to exceed stock
noise and reach at least 80% of the hand median.

Each setup charges the full recorded variant preparation, credits stock
preparation, and adds candidate client build CPU minus stock client build
CPU for the corresponding graph. Recorded preparation covers generation
where applicable, compilation, isolated dual-kernel audit, export and a
separate codec check for each candidate route. Teardown and initial
comparisons outside the recorded timing are excluded.

For N replays and R extra rebuilds, each round's net CPU saving is
N × (S − C) − (1 + R) × incremental setup CPU. The net fraction divides
by N × S + (1 + R) × (stock preparation CPU + stock client build CPU).
The report takes the median of each across rounds for 1, 10 and 100
replays, plus 100 replays with one extra rebuild at the midpoint. The
rebuild assumes the same costs and replay savings before and after it.
Break-even is the first positive replay count with nonnegative median
net CPU saving without a rebuild, or `never`.
