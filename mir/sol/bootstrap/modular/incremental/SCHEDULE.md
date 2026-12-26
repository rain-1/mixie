# Incremental root scheduling

`plan(expected, hits)` takes the target filename-to-digest map and the names of verified cache hits. It returns root keys in scale workload order. Every project namespace has an owner, including the three staged-only InstrTable objects. The separate root inventory in `scale/pins.json` identifies producers for shared standard and native modules. A shared module reuses a selected producer when possible and otherwise selects its first producer in workload order.

The scheduler takes cache-hit verification as an input. After compilation, the caller audits the resulting graph against the target digests and verifies it with both kernels.
