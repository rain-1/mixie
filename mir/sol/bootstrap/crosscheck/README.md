# Cross-checking the production importer

From the repository root, run the inventory followed by the independent reader.

```sh
python3 -B mir/sol/bootstrap/inventory/check.py
python3 -B mir/sol/bootstrap/crosscheck/check.py
```

The script compiles [inspect.rt](inspect.rt) with the pinned sibling
checkout's own encoding and MIR libraries. It compares all function and
declaration IDs and names, and the ordered direct call targets within
each function, against the Python importer. Rattle unpacks and repacks
each function and declaration, while Python reassembles the entire file
from the original item bytes. A flipped payload checksum must fail.
Supply one or more production `.mir` paths to check other units individually.

The default run also links from `cases::main`, removes unreachable
functions and declarations, serializes the remaining three crates and
executes them using production Rattle. The same fixture harness must
return zero. This exercises the actual retained code and its dependencies.
It does not prove that the extraction works for every program. The
inspection executable is an unproved diagnostic. Python handles the
outer file header, and the independent decoder starts at the payload.

After running the projection fixtures, add `--projection` to check and
replay their four crates as well. The reader reuses results only for
byte-identical core and inventory inputs.
