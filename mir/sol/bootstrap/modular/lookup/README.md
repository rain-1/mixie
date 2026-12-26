# Producer7 definition reads

The [independent timing trial](../replication/README.md) tried sharing
a sum in `successors`. On the original proof this definition accounted
for **7 of 9,519 successful body reads** (0.074%). It tied for 172nd
among 729 names. In the project namespace alone it ranked 15th of 69
names with 387 reads in total. The three leading project names were
Predicate (48), Memory (29) and Machine (28). The largest count overall
was 532 for the path equality definition.

**Stop tuning the sum.** Its containing definition is infrequently opened
and the measured change was within duplicate-stock variation. These are
reads across the whole proof graph, including libraries, not branch counts
or execution times. No inference about CPU share follows from the ranking.
A more useful test is whether two graphs repeat checks of common imports.

## How to reproduce

Use the [pinned Rattle checkout](../../../../WORKFLOW.md), its locked Cargo
dependencies and stock AnTT commands. From the repository root on kbld.uk,
use fresh directories and a populated Cargo cache.

```sh
d=mir/sol/bootstrap/modular/lookup
python3 -B "$d/probe.py" ../rattle/antt "$PWD/out/lookup-build"
taskset -c 1 python3 -B "$d/count.py" "$PWD/out/lookup-build" "$PWD/out/lookup"
python3 -B "$d/verify.py"
```

[The probe](probe.py) edits a disposable copy. It increments a counter
when the proved kernel's `globals::body_text` returns a nonempty definition
body after the visibility check. The driver resolves wire IDs via its
input table, including primitive modules, and prelude IDs via session
names. Two controls change only which of two constants a proof demands.
The selected body's counter is one and its unused twin is absent.

[The driver](count.py) requires both stock kernels to accept all ten
original claims without axioms before a diagnostic replay. It requires
byte-identical stdout to the proved stock kernel and identical counts
on two fresh runs. A second build in a new directory reproduced the
reports and counts, although the diagnostic executable hash differed.
The diagnostic never authorizes proof reuse. [Raw counts](reads.json)
include both controls and the fingerprints of the checked reports.
