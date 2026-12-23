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
outcomes, and writes depend on runtime inputs. Five cases cover an empty
range, both arms in a single loop, each arm alone, and the maximum
unsigned threshold. For each case, the original bytecode VM and the native
rendering of the generated client must match the expected return value and
every memory word.

Both AnTT kernels check the generated certificates. The projection
certificate for the full Words interpreter checks semantic agreement for
host-captured packed results. The C execution and the original bytecode
VM comparisons are differential checks. The proof of a Rattle execution
from initial bytes in the small projection demo has a separate scope.
This driver uses the Words interpreter as the compiler generator's
input. Self-applying the expanded optimizer and proving a Rattle replay
of a complete expanded projection chain remain separate milestones.

Each run prints its output directory under `out/expanded-projections/`.
It contains the evaluator and client proof projects and native libraries.
