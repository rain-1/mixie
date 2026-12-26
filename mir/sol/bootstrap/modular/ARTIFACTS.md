# Generated AnTT source store

Use a private store directory on the local filesystem. Each artifact is a file
named by a per-definition SHA-256 identity. Its contents are the exact generated
AnTT source bytes. The identity includes the store format version, the definition
name, its interface and body identities, its dependency graph, static facts,
and the tool and proof environment. Supply stable interface and body digest
strings and JSON-compatible facts and environment data with string keys.
Include all relevant emitter, toolchain, kernel, and proof settings in the
environment. The caller supplies the dependency graph and its opacity decisions.

An unfolded edge includes the dependency body. An opaque edge includes its
interface and makes descendants interface-only along that path. Dependency
names and visibility remain part of the identity on both kinds of paths.
Missing dependency records and cycles are input errors. Unreachable records
have no effect on the key.

Pass a reviewed expected source SHA-256 to both store operations. Obtain it
from a reviewed pin or an independent trusted result outside the store.
A missing, unreadable, or digest-mismatched file is a cache miss. Check source
bytes from either a hit or a fresh derivation in the stock kernels every time.
A hit can save generation. Kernel verdicts are never persisted.

Publication writes and synchronizes a private temporary file, atomically
renames it within the store, and synchronizes the directory. Concurrent writers
using the same identity and reviewed digest publish identical bytes. A process
killed before renaming can leave a hidden temporary file, which readers ignore.
The store assumes a caller-owned directory and its parent. There is no eviction
or cleanup service.

Run the four checks from a server checkout with the generated FastTake source:

```sh
cd mir/sol/bootstrap/modular
python3 -m unittest -v test_artifacts
```

The restart check publishes the real FastTake source in a child process using
the fixture digest and reads it after that process exits. It changes a
transitive dependency in the example graph and verifies the new identity
misses. Other tests cover opacity, flag changes, missing and corrupt files,
a killed writer, and concurrent publication.
