# Spaced donations

[The arena challenge](../../../../challenges/arena/decisions.scm) chooses
donations with at least two unchosen positions between each pair. The
[Rattle implementation](spaced.rt) borrows a slice of `u64` and scans
right to left. At each position it compares skipping the donation with
taking it and adding the optimum three positions ahead. It takes linear
time and uses three suffix scores, so additional storage is constant.

The totality contract requires each candidate take sum to fit in `u64`.
It covers the arena's positive integer input when the candidate sums
fit, and also permits zero and empty input. [The model](src/Scan.antt)
proves that the scan's score equals the natural-number recurrence in
Scheme, including the short-list cases. The source verifier checks
the index bound, the decreasing loop measure, the addition bound, and
the returned score.

From the repository root, run:

```sh
PATH="$PWD/../rattle/antt/target/release:$PATH" python3 -B mir/sol/challenges/spaced/check.py
```

The check replays the generated theorem with both AnTT kernels. It runs
the production Rattle MIR against Chez Scheme's results from the
original arena entry, including boundary values and a fixture that
would differ if only one position had to be skipped. An out-of-domain
sum checks that the exported Rattle scan faults at the addition.
