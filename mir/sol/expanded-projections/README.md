# Packed projections for a stateful Words client

Run from the repository root with the usual Rattle AnTT tools on `PATH`.

```sh
python3 mir/sol/expanded-projections/check.py
```

The check runs the packed evaluator with Mixie as its static and dynamic
input to obtain a generator. It runs that generator on the full Words
interpreter tree, then runs the returned compiler on `memory.word`.
The client's builders come from the returned packed arena. The bootstrap
certificate reads them back at their original handles, checks the
generator and compiler against their semantic definitions, and proves
that the decoded MIR implements the original Words program. The script
also regenerates the evaluator through the same chain and checks that
the independent C evaluator produces identical snapshots and arena bytes
for both workloads.

The client reads and updates an array in place. Its loop count, branch
outcomes, and writes depend on runtime inputs. Seven cases cover an empty
range, both arms in a single loop, each arm alone, and the maximum
unsigned threshold, plus lengths 255 and 256 around 2^63. For each case, the original bytecode VM and the native
rendering of the generated client must match the expected return value and
every memory word.

The [projection replay](../projection-chain/README.md) starts from the
packed inputs. It proves all four Rattle calls, the mode change and the
meaning of their results. The table decoded from the compiler's output
must equal the table used for native tests. [Threshold.antt](Threshold.antt)
proves that for any unsigned 64-bit threshold and any prefix of up to
256 words, the generated MIR counts words at least as large as the
threshold and subtracts it from each prefix word, saturating at zero.
It leaves the rest of the arena unchanged. The C and VM comparisons
remain differential tests. Ordinary optimizer self-application is
checked [separately](../expanded/README.md).

Both AnTT kernels recheck the selected claims and require empty axiom
lists. Each run prints its directory under `out/expanded-projections/`
with evaluator, client, chain and native artifacts.
