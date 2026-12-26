# Direct-generation differential checks

On kbld.uk, source the reviewed AnTT environment and pass the integrated
bootstrap directory and a fresh scratch path explicitly.

```sh
taskset -c 5 python3 -B modular/probes/differential/run.py "$ROOT/mixie/mir/sol/bootstrap" "$ROOT/p5-diff" > differential.jsonl
```

This run used the direct generators and the default AnTT probe generators
from integration commit `7339c12`, with the AnTT source build
`fb299996f3753ecd6075a4abf57dbdedb2b2803b0b095ffe10b724ccaa2bc976`.
Each comparison starts with a fresh probe and requires byte-for-byte output
equality and no probe directory from direct generation. Each evidence row
includes the output size and both SHA-256 digests, plus the hashes of the
three source files touched in the reviewed edit sequence.

The reviewed cold, proof, offsets and common inputs all exercise Take width
8 and Offsets. Cold also exercises Take widths 2, 4 and 16. The additional
case builds on common, changes the recursive Take cursor advance from 1 to 2,
and changes the checksum reads to two-byte words at a spacing of ten bytes.
That case exercises Take widths 3, 8 and 15 and checks that both changed
reductions appear in the generated source. The existing holdout is unused.

These observations measure source agreement and exercise AnTT elaboration
and normalization of the probe definitions. Full artifact audits and kernel
replays are part of the incremental workload.
