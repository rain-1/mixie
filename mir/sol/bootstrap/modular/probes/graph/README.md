# Retained staged graph verification

Run from the bootstrap directory with the scale environment loaded.

```sh
python3 -B modular/probes/graph/verify.py "$ROOT/probe-data1"
```

The verifier reads each retained case directly. It hashes every joint cache object
and each project's staged source tree, including the generated FastOffsets,
FastTake, and Codec sources. It parses the audit for both kernel summaries, zero
skipped proof files, successful completion, and axiom-free public claims and laws.
It compares the resulting object map, project source digests, item count, and
claim and law signature digests with the reviewed scale pins. The restart event
uses the cold graph pin.

Evidence groups identical results by scale pin and names every verified case.
The individual generated source hashes are also recorded. This check inspects
the retained files and audit logs without re-running elaboration or the kernels.

The initial and confirmation runs produced identical grouped evidence.
Compare a fresh run with [the common evidence](data1.json) by running
`python3 -B modular/probes/graph/verify.py /path/to/data | cmp - modular/probes/graph/data1.json`.
