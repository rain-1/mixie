# Bounded specialization plan

The planner computes strongly connected components of the approved definition
graph. Each component is admitted as a unit. The key combines its sorted
members with normalized static facts. A reservation is visible during the
request, so back edges and shared callees reuse it. Reordered or repeated
equal facts hit the same key. Conflicting facts request the general dynamic
variant directly.

The total budget includes each committed group variant once. An unsupported
effect, unavailable variant or exhausted budget discards the entire staged
request. The planner then tries the general dynamic variant, if one is
available throughout the approved dependency graph, and otherwise returns
stock. Request counts record the selected outcome. The variant table records
the distinct admitted groups and their byte costs.

The approved Take graph includes the recursive `FastTake.batch` and the
`packed-region` wrapper with its helpers. The Offsets graph includes
recursive `FastOffsets.walk` and the `full-blocks` wrapper with its initial
state. Calls to `InstrTable.Bytes`, `InstrTable.Checksum` and the parser
argument remain opaque. `Wire.packed` and the Unit call sites have explicit
edges to the checked public entry points. These edges permit the existing
link rewrites only. The client bodies and imported definitions are outside
the specialization boundary and may not be inlined.

`choose(sizes, budget)` considers Take then Offsets. Each supplied size
represents the entire generated module, including helpers and checked laws.
The planner charges that cost on the recursive group and gives its wrappers
zero incremental cost. A missing size makes that module unavailable. These
checked modules supply only the specialized candidate, so a rejected module
uses stock. Selection neither generates source nor checks proofs. The caller
must use the independently checked artifacts and apply the existing link-site
checks.

Run the planner checks with
`python3 -m unittest discover -s mir/sol/bootstrap/modular -p test_planner.py -v`.
