# Archived opportunity report

— means the definition was outside the archived ranking.

Attributed step totals before the top-25 cut: 23,956,736 stock, 19,872,509 staged.

### RIV-157 attributed interpreter steps

| Definition | Stock | Staged |
| --- | ---: | ---: |
| InstrTable.Bytes.take | 4,934,644 | 971,492 |
| std.List.Defs.◌++◌ | 4,482,281 | 4,474,851 |
| InstrTable.Checksum.drop-front | 2,474,080 | 756,754 |
| InstrTable.Bytes.length | 1,625,259 | 1,624,557 |
| InstrTable.Checksum.take-front | 1,260,597 | 633,772 |
| InstrTable.Bytes.value-le | 805,788 | — |
| InstrTable.Wire.decode | 667,015 | 666,812 |
| InstrTable.Bytes.all-bytes | 576,652 | 576,652 |
| InstrTable.Bytes.bytes-eq | 517,831 | 517,831 |
| InstrTable.Types.nth | 505,660 | 505,660 |
| InstrTable.Bytes.andthen | 485,241 | 485,203 |
| InstrTable.Link.walk | 473,297 | 471,789 |
| InstrTable.Pinned.spread | 459,787 | 459,788 |
| InstrTable.Wire.encode | 382,315 | 358,728 |
| InstrTable.Wire.lookup-variant | 366,789 | 372,767 |
| InstrTable.Wire.decode-fields | 358,311 | 358,243 |
| InstrTable.Link.walk-fields | 319,355 | 319,342 |
| InstrTable.Wire.encode-fields | 274,925 | 257,191 |
| InstrTable.Checksum.mix | 217,974 | — |
| InstrTable.Bytes.yield | 217,197 | 217,197 |
| InstrTable.Query.tally | 209,587 | 209,587 |
| InstrTable.Wire.repeat | 177,393 | 177,175 |
| InstrTable.Link.member | 134,768 | 134,256 |
| InstrTable.Types.rvalue | 103,994 | 103,994 |
| InstrTable.Lower.size-node.@3 | 86,611 | 86,636 |
| InstrTable.FastTake.batch.@0 | — | 2,463,474 |
| InstrTable.FastOffsets.walk | — | 800,675 |

### RIV-157 summed item timing (ns)

| Definition | Stock | Staged |
| --- | ---: | ---: |
| InstrTable.Bind.decode-pinned.@unfolding | 2,333,889,129 | 1,168,515,730 |
| InstrTable.Accounting.coverage-complete.@unfolding | 45,040,682 | 43,683,887 |
| InstrTable.Accounting.instruction-count.@unfolding | 22,437,991 | 22,831,563 |
| InstrTable.Accounting.call-edge-count.@unfolding | 10,411,403 | 8,937,257 |
| InstrTable.Accounting.assign-count.@unfolding | 9,767,790 | 7,021,851 |
| InstrTable.Fn.EmitterEmitLinked.fn-emitter-emit-linked | 8,219,416 | — |
| InstrTable.Accounting.return-count.@unfolding | 7,966,452 | — |
| InstrTable.Accounting.store-count.@unfolding | 7,820,232 | 10,503,836 |
| InstrTable.Fn.AnalysisAnalyze.fn-analysis-analyze | 7,414,106 | — |
| native.Bool.leb-eq-true_iff.@unfolding | 5,912,468 | — |
| InstrTable.Accounting.call-count.@unfolding | — | 8,351,830 |
| InstrTable.Accounting.allocate-count.@unfolding | — | 8,303,908 |
| InstrTable.Accounting.branch-count.@unfolding | — | 8,281,553 |
| InstrTable.Accounting.goto-count.@unfolding | — | 7,211,224 |

## RIV-145 kernel operations

Each row gives separate medians for call counts and exclusive time.
Operations are aggregate kernel probes.

### producer7 (2 diagnostic observations)

| Operation | Calls | Exclusive ms |
| --- | ---: | ---: |
| kernel.judge | 7,261.0 | 136.059 |
| kernel.prepare | 7,261.0 | 42.075 |
| kernel.part | 7,261.0 | 40.061 |
| kernel.replay | 1.0 | 34.336 |
| conversion.opened | 93,616.0 | 33.850 |
| arena.build | 513,562.0 | 30.792 |
| reduce.eager | 35,618.0 | 21.838 |
| lookup.local.other | 624,749.0 | 18.953 |
| reduce.open | 51,339.0 | 14.111 |
| lookup.base.other | 341,747.0 | 13.400 |
| conversion | 69,975.0 | 11.675 |
| normal.open | 190,051.0 | 10.840 |
| input.register | 1.0 | 8.290 |
| lookup.local.zero | 260,750.0 | 7.920 |
| input.read | 1.0 | 6.902 |
| normal.eager | 108,030.0 | 6.444 |
| lookup.base.zero | 106,975.0 | 4.380 |
| operation.strict | 3,651.0 | 0.906 |
| head.eager | 4,086.0 | 0.652 |
| literal.infer | 2,511.0 | 0.221 |
| head.open | 229.0 | 0.050 |
| literal.load | 275.0 | 0.018 |
| operation.lazy | 78.0 | 0.015 |

### rolling-proofs (1 diagnostic observations)

| Operation | Calls | Exclusive ms |
| --- | ---: | ---: |
| kernel.judge | 68,206 | 2,419.303 |
| reduce.eager | 1,769,890 | 1,053.036 |
| conversion.opened | 2,761,144 | 798.706 |
| kernel.prepare | 68,206 | 706.968 |
| kernel.part | 68,206 | 599.024 |
| kernel.replay | 1 | 574.761 |
| arena.build | 12,956,059 | 506.703 |
| reduce.open | 1,626,396 | 367.594 |
| lookup.base.other | 14,684,624 | 355.254 |
| lookup.local.other | 18,192,219 | 354.313 |
| normal.eager | 7,022,505 | 240.682 |
| normal.open | 6,035,307 | 224.465 |
| input.read | 1 | 207.907 |
| conversion | 1,867,870 | 204.657 |
| input.register | 1 | 188.600 |
| lookup.local.zero | 7,216,435 | 141.678 |
| lookup.base.zero | 3,096,224 | 80.881 |
| operation.strict | 162,038 | 28.353 |
| head.eager | 193,501 | 23.965 |
| literal.infer | 253,521 | 22.361 |
| operation.lazy | 28,008 | 5.188 |
| literal.load | 25,831 | 4.001 |
| head.open | 8,449 | 2.359 |

### self-application (1 diagnostic observations)

| Operation | Calls | Exclusive ms |
| --- | ---: | ---: |
| reduce.eager | 4,796,790 | 5,887.382 |
| kernel.judge | 18,505 | 1,095.060 |
| normal.eager | 13,556,141 | 1,074.590 |
| arena.build | 9,589,052 | 767.569 |
| conversion.opened | 1,062,171 | 617.043 |
| lookup.local.other | 14,480,777 | 562.325 |
| kernel.prepare | 18,505 | 312.127 |
| kernel.part | 18,505 | 310.489 |
| kernel.replay | 1 | 248.397 |
| reduce.open | 582,956 | 234.877 |
| lookup.local.zero | 5,864,915 | 223.910 |
| lookup.base.zero | 3,430,202 | 178.053 |
| normal.open | 2,385,144 | 175.854 |
| conversion | 668,601 | 139.014 |
| lookup.base.other | 2,742,316 | 130.644 |
| operation.strict | 159,931 | 57.360 |
| input.register | 1 | 44.445 |
| head.eager | 191,265 | 44.238 |
| operation.lazy | 109,113 | 31.795 |
| literal.infer | 240,779 | 28.731 |
| input.read | 1 | 22.643 |
| head.open | 3,836 | 2.112 |
| literal.load | 17,175 | 1.323 |
