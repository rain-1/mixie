# Independent stock roots

Run from the bootstrap directory with stock `antt` and `antt-core` on
`PATH` and the standard library available through `reuse/definitions.py`.

```sh
taskset -c 0 python3 modular/scale/roots.py /path/to/fresh/work
```

Each project copies its original sources into scratch and updates the
native and standard-library mounts. The frontend emits into an independent
cache for each root. Both stock kernels replay the full cache with one
worker and show two representative public claims per root. Every shown
claim must have zero axioms. The audit checks the module and item counts
and verifies that replay preserved the cache objects.

`roots.json` pins source content, complete object-set identity, and shown
claim signature identity for each root. Audit logs stay in the individual
scratch projects. The unit test flips a digit in one pinned object-set
identity and checks that the gate refuses it.
