# Linked checker reachability

Run from the repository root with GDB and the pinned Rattle toolchain.
GDB needs permission to trace the checker process it launches.

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
python3 -B mir/sol/bootstrap/reach/replay.py
```

The replay reads the linked build directory from `out/sw3/linked.txt` and
the core proof cache location from `out/direct/cachepath`. It compares
acceptance and type-mismatch refusals for the direct judgment suite, then
rechecks the full cache with both stock kernels and the candidate's proved
kernel. Finally, it runs the candidate with one proof-checking worker under
GDB and requires both temporary normalizer breakpoints to fire before a
successful exit. The proof-checking and debugger logs go under
`out/reach3/<build-directory>`.

To replay against the existing direct build, pass
`--work out/direct --candidate antt-core`. To supply another proof cache
directory, pass `--cache <directory>`.
