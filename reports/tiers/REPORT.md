# Scheme optimization results

**194 of 220 programs (88.2%)** produced correct answers on the checked inputs, stayed within their growth targets and used less guest work than the source. Compiler passes accounted for 186 wins and saved lessons for 8.

[Every program and its source](../../challenges/tiers/SCORES.md) · [How scoring works](../../TIERS.md#how-scoring-works) · [Counterexample search](../../reports/refinement/REPORT.md) · [Lifetime experiment](../../reports/lifetime/REPORT.md) · [Window experiment](../../reports/windows/REPORT.md) · [Dominance experiment](../../reports/dominance/REPORT.md) · [Raw measurements](../../challenges/tiers/baseline.scm)

## Progress on the same inputs

| Run | Easy / 67 | Medium / 108 | Hard / 45 | Base wins | With lessons | Declines |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Initial tiers](../../challenges/tiers/before-demand.scm) | 48 | 82 | 26 | 144 | **156** | 49 |
| [Demand analysis](../../challenges/tiers/before-derived.scm) | 49 | 82 | 26 | 145 | **157** | 49 |
| [Derived representations](../../challenges/tiers/before-dominance.scm) | 54 | 92 | 37 | 171 | **183** | 22 |
| [Dominance](../../challenges/tiers/before-windows.scm) | 54 | 93 | 37 | 172 | **184** | 21 |
| [Windows](../../challenges/tiers/before-lifetime.scm) | 55 | 95 | 38 | 176 | **188** | 17 |
| [Lifetimes](../../challenges/tiers/before-refinement.scm) | 55 | 97 | 39 | 183 | **191** | 14 |
| [Refinement](../../challenges/tiers/before-event-history.scm) | 55 | 97 | 42 | 186 | **194** | 8 |
| [Current](../../challenges/tiers/baseline.scm) | 55 | 97 | 42 | 186 | **194** | 8 |

The exercises and ratings are local. We designed analyses after studying misses. These numbers measure progress on a visible testbed. The [frozen transfer experiment](../../TRANSFER.md) addresses a different question.

## What changed since the previous run

| Program | Previous outcome | Previous work | Current outcome | Current work | Current plan |
| --- | --- | ---: | --- | ---: | --- |
| [repeat-distance](../../challenges/arena/neighbors.scm#L38) | win | 32,483 | win | 27,673 | events |
| [stock-span](../../challenges/arena/open.scm#L15) | no-saving | 23,349 | no-saving | 17,986 | events |

Both [event programs](../../TIERS.md#when-a-position-suffices) only need the position of the first hit. A counter replaces their history array. Stock span still costs more than the original scan.

## Largest reductions

Across all 220 programs, **101** wins cut work by at least 10× and **23** by at least 100×. Ratios divide original by generated work at the indicated shared size. We count guest-machine transitions and collection operations, excluding compilation and integer bit costs. The ratios describe these inputs and do not measure elapsed time.

| Program | Tier | n | Original | Generated | Ratio | Plan |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| [edit-distance](../../examples/edit-distance.scm#L1) | hard | 7 | 6,182,832 | 11,755 | 525.97× | grid |
| [two-of-each](../../challenges/arena/sums.scm#L20) | medium | 8 | 469,086 | 1,598 | 293.55× | translations |
| [dice-parity](../../challenges/arena/combinations.scm#L1) | hard | 11 | 14,437,448 | 53,544 | 269.64× | translations |
| [weighted-chain](../../challenges/tiers/hard.scm#L108) | hard | 12 | 487,341 | 1,810 | 269.25× | threshold |
| [increasing-subsequence](../../challenges/arena/order.scm#L1) | medium | 12 | 446,391 | 1,690 | 264.14× | threshold |
| [inventory-cycle](../../challenges/arena/schedules.scm#L35) | hard | 10 | 580,965 | 2,257 | 257.41× | recursive-summary |
| [trading](../../examples/trades.scm#L1) | medium | 12 | 380,871 | 1,552 | 245.41× | recursive-summary |
| [decreasing-weight](../../challenges/arena/order.scm#L8) | hard | 12 | 413,631 | 1,690 | 244.75× | threshold |
| [increasing-count](../../challenges/arena/order.scm#L15) | hard | 12 | 389,061 | 1,690 | 230.21× | threshold |
| [deletion-cost](../../challenges/deletion-cost.scm#L1) | medium | 8 | 2,881,350 | 14,886 | 193.56× | grid |
| [shortest-supersequence](../../challenges/arena/grids.scm#L1) | hard | 8 | 2,262,897 | 13,510 | 167.50× | grid |
| [no-three](../../challenges/tiers/medium.scm#L84) | medium | 13 | 351,876 | 2,128 | 165.36× | recursive-summary |
| [line-alignment](../../challenges/arena/grids.scm#L32) | hard | 6 | 1,315,229 | 9,810 | 134.07× | grid |
| [distinct-words](../../challenges/tiers/hard.scm#L34) | hard | 18 | 745,738 | 5,835 | 127.80× | checkpoints |
| [asymmetric-edit](../../challenges/tiers/medium.scm#L114) | medium | 6 | 1,377,567 | 10,938 | 125.94× | grid |

## Where the wins came from

The table groups programs by the plan the compiler actually chose. Each program appears once. The final column links to the largest win in that group.

| Plan | Generated | Wins | No saving | Growth miss | Largest reduction |
| --- | ---: | ---: | ---: | ---: | --- |
| recursive-summary | 55 | 50 | 5 | 0 | [inventory-cycle](../../challenges/arena/schedules.scm#L35) (257.41×) |
| threshold | 18 | 18 | 0 | 0 | [weighted-chain](../../challenges/tiers/hard.scm#L108) (269.25×) |
| grid | 22 | 18 | 4 | 0 | [edit-distance](../../examples/edit-distance.scm#L1) (525.97×) |
| index | 15 | 15 | 0 | 0 | [outside](../../examples/except.scm#L1) (24.16×) |
| tree | 15 | 14 | 1 | 0 | [sum-leaf-distances](../../challenges/arena/open.scm#L34) (54.58×) |
| frontier | 10 | 10 | 0 | 0 | [collision-times](../../challenges/tiers/medium.scm#L60) (8.46×) |
| translations | 10 | 9 | 1 | 0 | [two-of-each](../../challenges/arena/sums.scm#L20) (293.55×) |
| indexed-view | 10 | 9 | 0 | 1 | [min-removals](../../challenges/arena/order.scm#L43) (37.00×) |
| membership | 6 | 4 | 2 | 0 | [square-partner](../../challenges/arena/pairs.scm#L16) (6.12×) |
| events | 5 | 4 | 1 | 0 | [repeat-distance](../../challenges/arena/neighbors.scm#L38) (4.45×) |
| live-return | 4 | 4 | 0 | 0 | [product-except-self](../../challenges/tiers/medium.scm#L1) (8.15×) |
| responses | 4 | 4 | 0 | 0 | [until-zero](../../challenges/tiers/easy.scm#L31) (8.99×) |
| tree-modes | 3 | 3 | 0 | 0 | [tree-cameras](../../challenges/tiers/hard.scm#L60) (74.57×) |
| refinement | 6 | 3 | 2 | 1 | [palindrome-pieces](../../challenges/tiers/hard.scm#L23) (7.85×) |
| endpoints | 3 | 3 | 0 | 0 | [longest-balanced-bits](../../challenges/tiers/medium.scm#L23) (11.90×) |
| list-builder | 3 | 3 | 0 | 0 | [backwards](../../challenges/tiers/easy.scm#L8) (21.90×) |
| moving-index | 2 | 2 | 0 | 0 | [affine-subarrays](../../challenges/arena/combinations.scm#L34) (5.15×) |
| path-summary | 2 | 2 | 0 | 0 | [rotating-ledgers](../../challenges/tiers/hard.scm#L148) (29.90×) |
| grid-modes | 2 | 2 | 0 | 0 | [affine-gaps](../../challenges/tiers/hard.scm#L132) (68.96×) |
| ordered-region | 2 | 2 | 0 | 0 | [shortest-signed](../../challenges/tiers/hard.scm#L89) (5.29×) |
| grouped-scan | 2 | 2 | 0 | 0 | [histogram](../../challenges/arena/beyond.scm#L9) (6.49×) |
| checkpoints | 2 | 2 | 0 | 0 | [distinct-words](../../challenges/tiers/hard.scm#L34) (127.80×) |
| live-moments | 2 | 2 | 0 | 0 | [odd-subarray-sum](../../challenges/arena/open.scm#L22) (10.80×) |
| simulation | 1 | 1 | 0 | 0 | [increasing-triplet](../../challenges/arena/open.scm#L68) (7.32×) |
| rolling-fold | 1 | 1 | 0 | 0 | [max-window-sum](../../challenges/arena/open.scm#L54) (13.70×) |
| window-registers | 1 | 1 | 0 | 0 | [sliding-max](../../challenges/arena/beyond.scm#L59) (1.70×) |
| support-box | 1 | 1 | 0 | 0 | [target-cardinality](../../challenges/arena/sums.scm#L60) (6.75×) |
| budget | 1 | 1 | 0 | 0 | [bounded-knapsack](../../challenges/arena/sums.scm#L47) (2.26×) |
| branches | 1 | 1 | 0 | 0 | [subset-dispersion](../../challenges/tiers/hard.scm#L156) (67.93×) |
| live-rows | 1 | 1 | 0 | 0 | [transpose-edit](../../challenges/tiers/hard.scm#L124) (115.64×) |
| support-strip | 1 | 1 | 0 | 0 | [bracket-completions](../../challenges/tiers/hard.scm#L42) (32.95×) |
| single-path | 1 | 1 | 0 | 0 | [is-subsequence](../../challenges/tiers/easy.scm#L80) (1.31×) |

## Where the compiler still loses

**16** generated programs tied or lost on the shared input, **2** missed the growth bound and **8** had no plan. The table lists every generated non-win. The [complete scorecard](../../challenges/tiers/SCORES.md) includes every decline and the [raw rows](../../challenges/tiers/baseline.scm) include both growth sweeps where available.

| Program | Tier | n | Original | Generated | Ratio | Outcome |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| [gap-three](../../challenges/arena/pairs.scm#L10) | easy | 48 | 177 | 11,503 | 0.02× | no-saving |
| [split-into-triples](../../challenges/arena/decisions.scm#L46) | medium | 15 | 142 | 6,922 | 0.02× | no-saving |
| [double-exists](../../challenges/arena/pairs.scm#L5) | easy | 48 | 485 | 12,412 | 0.04× | no-saving |
| [wildcard-match](../../challenges/arena/grids.scm#L6) | hard | 8 | 1,104 | 11,542 | 0.10× | no-saving |
| [balanced-scales](../../challenges/arena/sums.scm#L14) | medium | 10 | 3,211 | 30,956 | 0.10× | no-saving |
| [stock-span](../../challenges/arena/open.scm#L15) | medium | 48 | 4,471 | 17,986 | 0.25× | no-saving |
| [binary-inversions](../../challenges/arena/scans.scm#L38) | easy | 64 | 3,162 | 8,384 | 0.38× | no-saving |
| [sign-runs](../../challenges/arena/schedules.scm#L30) | easy | 48 | 4,356 | 10,540 | 0.41× | no-saving |
| [longest-palindrome](../../challenges/arena/beyond.scm#L39) | medium | 24 | 72,582 | 165,496 | 0.44× | no-saving |
| [four-sum](../../challenges/arena/open.scm#L2) | hard | 14 | 170,105 | 351,760 | 0.48× | no-saving |
| [first-leaf](../../challenges/tiers/easy.scm#L85) | easy | 64 | 3,861 | 6,900 | 0.56× | no-saving |
| [minimum-credit](../../challenges/tiers/easy.scm#L57) | easy | 64 | 2,965 | 4,975 | 0.60× | no-saving |
| [zip-distance](../../challenges/tiers/easy.scm#L75) | easy | 96 | 9,341 | 14,088 | 0.66× | no-saving |
| [zip-product](../../challenges/arena/grids.scm#L50) | easy | 96 | 6,941 | 10,056 | 0.69× | no-saving |
| [mismatches](../../challenges/mismatches.scm#L1) | easy | 128 | 9,640 | 13,768 | 0.70× | no-saving |
| [prefix-repairs](../../challenges/tiers/medium.scm#L44) | medium | 12 | 487,341 | 595,127 | 0.82× | growth-miss |
| [budgeted-replacements](../../challenges/arena/schedules.scm#L59) | medium | 18 | 4,115 | 4,580 | 0.90× | no-saving |
| [first-singleton](../../challenges/tiers/easy.scm#L42) | easy | 48 | 127,481 | 15,193 | 8.39× | growth-miss |

Run `make reports` to regenerate the tables or `make tiers CHALLENGE=histogram` to inspect a single transformation. [More experiment reports](../../reports/README.md).
