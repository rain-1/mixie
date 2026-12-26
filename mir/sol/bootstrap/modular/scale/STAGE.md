# InstrTable staging

`stage.prepare(root, cache, sources, event, staged)` creates an InstrTable
project inside an existing event directory. It returns the project path and
the names of any validated generated-source cache hits. Keep the table
elaboration cache and the generated-source cache across events in the same arm.

Both arms build from the reviewed table and apply the edits in `step.py`.
The staged arm reuses the original FastTake and FastOffsets generators,
Wire and Unit call-site substitutions, and in-table Codec module. Codec
validates that the substituted source bodies match those under the two open
decoder and encoder laws.

| Event | Change relative to previous event | Expected staged source hits |
| --- | --- | --- |
| Cold | Start from the reviewed table | None |
| Restart | Repeat with the same sources | Take, Offsets |
| Proof | Edit the instruction-count proof | Take, Offsets |
| Offsets | Edit Checksum | Take |
| Common | Edit Bytes | None |

A hit requires the current derivation identity and the pinned generated-source
digest. Probe elaboration can share prerequisite objects with the arm's cache.
A generated-source cache hit carries no kernel verdict. The caller elaborates
the table and checks the six stock claims plus, for the staged arm, the six
additional laws on both kernels.
