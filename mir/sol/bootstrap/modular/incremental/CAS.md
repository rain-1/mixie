# Incremental AnTT object store

The caller supplies the expected flat object manifest with a lowercase SHA-256
digest per `.oantt` filename. `blob(store, digest)` returns the flat path for
that identity.

`restore(store, cache, expected)` requires an absent or empty cache owned by the
caller. It copies bytes, verifies them before exposing them under an object
filename, and returns the hit names in sorted order. Absent, corrupt, symlink,
and nonregular blob entries are misses. Use a fresh cache when retrying an
interrupted restore.

`publish(store, cache, expected)` verifies the cache against the full manifest,
then stages verified copies under the store before atomically installing each
blob. Concurrent publishers can share a store. A process interruption can leave
an unreferenced staging directory or a subset of published blobs, and readers
only look up the exact digest filenames. The caller must keep both directory
paths under its control and own cache mutations during each call.
