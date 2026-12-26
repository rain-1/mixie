# Incremental Mini-AnTT modules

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
