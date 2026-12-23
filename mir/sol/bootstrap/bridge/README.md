# Reduction-mode control bridge

```sh
mkdir -p out/typed3 out/specialize2
python3 mir/sol/bootstrap/typed/export.py out/typed3/graph.json
bash mir/sol/bootstrap/specialize/build.sh "$PWD/out/specialize2/driver"
python3 mir/sol/bootstrap/bridge/control.py --graph out/typed3/graph.json --output out/bridge3/native.json
```

The typed exporter reads the stock and specialized verifier dumps from
`out/direct`. The bridge validates the export against a fresh read of those
snapshots. It identifies mode operands by their typed argument positions and
rustc local IDs. Each mode branch becomes a B1 branch whose two continuations
carry the original block IDs. Each mode-taking call becomes a B1 linked-call
request with the callee identity and its actual literal, inherited or dynamic
mode flow. An unbound mode leaves the original verifier control available.

The bridge decodes and validates the residual before recovering an edit. A
residual jump supplies a block identity. A linked residual with a static mode
supplies a callee variant. The bridge applies those edits to the stock MIR
listing and compares the complete result to the independently validated direct
listing, skipping the printer's allocation dumps. The edit plan retains the
original return and unwind targets. On the current snapshots, 143 distinct B1
requests cover 222 site/context pairs and produce 24 jumps, 114 forwarded calls
and 15 literal-mode calls.

The requests project individual control sites. Verifier proof data,
environments, declarations, memory effects and stack checks stay in the
original MIR. The comparison covers the emitted edit plan for the pinned
snapshots. Linking a checker from this plan and proving preservation across
recursive calls require separate work.

To compare another emitter, add its module to `PYTHONPATH` and pass
`--emitter module_name`. The module must expose `emit(request)` and return
`(status, words)`. The Python entry point is
`control.compare(direct_directory, emit, graph_path)`, which returns the site
records, direct edit counts and distinct request count. With no graph path, it
uses the graph read directly from the audited snapshots.
