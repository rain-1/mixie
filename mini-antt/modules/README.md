# Incremental Mini-AnTT modules

## In-memory builds

Load `mini-antt/modules/graph.ss` from the repository root. Call
`(build-modules declarations previous)` with a list of declarations of the
form `(name (import ...) term)`. Pass `#f` for the first build and pass the
returned bundle for the next build. Use `(module-run bundle name n)` to
apply an export to a natural number. `(module-bundle-recompiled bundle)`
returns the names compiled during that build in dependency order.

Each export and import has type `Nat -> Nat`. The checker checks each term
under its explicit imports, and `compile-core` compiles the corresponding
function with one parameter per import. Linking applies that function to
the already linked imports. Two consumers of an import can share its
linked function. The graph rejects missing imports, cycles, duplicate
names and imports, and ill-typed exports.

The cache lives in the supplied bundle. Treat bundles as opaque. An entry
is reused when its source and ordered import identities match. Replacing
an entry invalidates its consumers transitively, even if the edit leaves
its behavior equivalent. Build failures leave previous bundles usable.
This prototype accepts finite, acyclic source syntax, supports one export
per declaration, and has no persistent object files or recursive imports
between modules.

Run `chezscheme --script mini-antt/modules/test.ss` from the repository root.

## Persistent builds

The [Python driver](persistent.py) and [Chez worker](worker.ss) support
`Nat → Nat` and `List Nat → Nat` exports and imports. From the repository
root, `make mini-persistent` runs the store and cross-process tests. For
a worked application see [the word readers](../clients/workload.py).

Each build orders the dependency graph and starts a fresh Chez process.
The worker checks each declaration under explicit typed imports and
then links the curried residual to earlier exports. A cache entry stores
raw Scheme syntax. A hit skips `compile-core` for that declaration.
Type checking, residual validation, Chez evaluation and linking still run.
A 100-definition chain, a diamond and a disconnected export exercise reuse
and invalidation across processes.

The [store](store.py) hashes a version, name, source, domain, ordered import
names and keys, compiler source identity, provenance and an environment
label. The caller supplies extra provenance and should change the label
when changing runtime assumptions. Before evaluation the worker matches
a cached residual structurally to the checked core, including literals,
operators, binders and indices. Invalid or stale entries become misses.
Source and cache files must contain exactly one datum. Failure of any
declaration prevents publication of the build's new entries.

Use trusted project inputs and a private POSIX cache directory. The integrity
checks assume trusted local writers. The default limits are 1,024 entries and 64 MiB,
with oldest-write eviction. Writers share a lock and publish by atomic replacement. A single
pending file can temporarily add up to one entry's size. An interrupted
write may leave that file until the next eligible write. A refused write
still permits execution of the just-compiled program. The store provides
no transaction spanning multiple files or guarantee of crash durability.
