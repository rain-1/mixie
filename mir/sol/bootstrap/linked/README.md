# Linked production Rattle MIR

Run from the Mixie root with the pinned compiler in `.tools/rattle` and the
Rattle checkout beside Mixie.

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir -p out/sol/linked/tmp
export TMPDIR="$PWD/out/sol/linked/tmp"
python3 -B mir/sol/bootstrap/linked/check.py
```

The check compiles core, a fixture client with a separate user dependency,
and the existing Frog source with `rattle mir`. It reproduces all four
compiler artifacts byte for byte from the imported crate tables. The client
reaches a user-defined enum layout, a cross-crate function, and core slice
and arithmetic helpers. The Frog regression reaches both calls to `gap`
and a generic core slice-length helper.

`importer.read_unit(path)` decodes the signatures, variables, generic
terms, representation declarations and nested MIR nodes. Pass a mapping
from qualified names to `(file, line, column)` to retain available source
anchors alongside exact MIR byte offsets. The stock `rattle mir` format has
no source-position table. The fixture supplies function declaration
anchors from its sources. All decoded operations retain their precise
artifact offsets.

`importer.link(units, qualified_entry)` builds the reachable function and
declaration tables by Rattle item ID. Direct references retain their
generic arguments and sites, and the linker checks call and generic
argument counts. The fixture rejects a removed callee, duplicate symbols,
and swapped symbol IDs. A trusted build's SHA-256 digest can also be passed
as `expected_sha256` to `read_unit` to detect substitution of an entire
artifact or of a same-ID body. The MIR format identifies a callee by its
item ID, so a body substituted under the original ID requires independent
build evidence to detect. The digest guard is optional and its values come
from the caller's build. The importer accepts new bodies in the pinned
wire format without a digest catalog.

The table preserves compiler layout declarations, including field order,
discriminants, tag type, alignment and niches. Concrete generic layout
instantiation and execution belong to later stages. Method dispatch and
indirect or foreign callees need more linking support before those paths
can be imported as a closed table. This adapter currently refuses them.
`encode_unit` reassembles crate files from the original packed records.
Editing the decoded syntax and emitting changed MIR is outside its scope.
