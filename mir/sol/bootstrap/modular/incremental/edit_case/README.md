# Independent ABI proof edit

From the bootstrap directory with the verifier toolchain on PATH, pass the
integrated live entry point, a populated stock store, and a fresh scratch path.
To seed the store, run the live entry point with `--store /path/to/stock-store`
against its default stock sources.

```sh
python3 -B modular/incremental/edit_case/check.py \
  modular/incremental/live.py /path/to/stock-store /path/to/new-scratch
```

The harness copies the ten projects' configurations and sources and clones the
stock store. It adds parentheses around the proof of `SolBootstrapABI.load-address` and
checks the edited tree against the cloned store and an empty store. Both
runs must report identical public signatures, kernel statuses, source and
compiled object identities, and item counts. The guarded run must restore
objects and check fewer roots than the clean run.

The harness then replaces the proof with the local premise `inside` while
keeping the theorem statement intact. The verifier must reject it with a
type error in `load-address` even with the populated store. The scratch
directory retains both joint audits and the compiler diagnostic.

The second test adds a theorem in MirSem. Run it from the same directory
with a new scratch path.

```sh
python3 -B modular/incremental/edit_case/transitive.py /path/to/stock-store /path/to/new-scratch
```

It requires rebuilding MirSem and its three consumers, a larger checked item
count, clean-equivalent proof and object hashes, and no new persistent blobs.
