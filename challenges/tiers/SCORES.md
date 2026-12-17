# Tiered Scheme results

[Highlights and history](../../reports/tiers/REPORT.md) · [How to run and read this benchmark](../../TIERS.md) · [Raw measurements](../../challenges/tiers/baseline.scm)

Base counts the selected plans produced by compiler passes. With lessons includes the saved rules, which run before the final search. Each group shows correct plans, growth passes and wins. A win must also cost less on the shared input.

| Cohort | Tier | Tasks | Base plans | Growth | Wins | With lessons | Growth | Wins | Extra wins |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| new | easy | 20 | 17 | 16 | 13 | 19 | 18 | 15 | +2 |
| new | medium | 20 | 18 | 17 | 17 | 19 | 18 | 18 | +1 |
| new | hard | 20 | 19 | 19 | 19 | 19 | 19 | 19 | +0 |
| new | total | 60 | 54 | 52 | 49 | 57 | 55 | 52 | +3 |
| legacy | easy | 47 | 43 | 43 | 37 | 46 | 46 | 40 | +3 |
| legacy | medium | 88 | 82 | 82 | 78 | 84 | 84 | 79 | +1 |
| legacy | hard | 25 | 24 | 24 | 22 | 25 | 25 | 23 | +1 |
| legacy | total | 160 | 149 | 149 | 137 | 155 | 155 | 142 | +5 |
| all | easy | 67 | 60 | 59 | 50 | 65 | 64 | 55 | +5 |
| all | medium | 108 | 100 | 99 | 95 | 103 | 102 | 97 | +2 |
| all | hard | 45 | 43 | 43 | 41 | 44 | 44 | 42 | +1 |
| all | total | 220 | 203 | 201 | 186 | 212 | 210 | 194 | +8 |

A star marks a plan from the saved library. Work counts use the same input and include guest transitions and collection charges. Ratio is original work divided by generated work. A dash means the compiler declined. Select a name to read the program.

## New · Easy

| Program | Family | Target | n | Original | Generated | Ratio | Plan | Outcome |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [running-balances](../../challenges/tiers/easy.scm#L2) | lists | linear | 48 | 60482 | 4399 | 13.75× | list-builder | win |
| [backwards](../../challenges/tiers/easy.scm#L8) | lists | linear | 48 | 48914 | 2234 | 21.90× | list-builder | win |
| [push-zeros](../../challenges/tiers/easy.scm#L13) | lists | linear | 48 | 43898 | 2858 | 15.36× | list-builder | win |
| [right-champions](../../challenges/tiers/easy.scm#L20) | scans | linear | 64 | 75802 | 11233 | 6.75× | responses ★ | win |
| [alternating-run](../../challenges/tiers/easy.scm#L25) | scans | linear | 64 | 144538 | 14406 | 10.03× | recursive-summary | win |
| [until-zero](../../challenges/tiers/easy.scm#L31) | scans | linear | 64 | 104954 | 11681 | 8.99× | responses ★ | win |
| [keep-last](../../challenges/tiers/easy.scm#L36) | hashing | linear | 48 | 53018 | 12655 | 4.19× | indexed-view | win |
| [first-singleton](../../challenges/tiers/easy.scm#L42) | hashing | linear | 48 | 127481 | 15193 | 8.39× | indexed-view | growth-miss |
| [balance-points](../../challenges/tiers/easy.scm#L49) | scans | linear | 48 | 44681 | 5610 | 7.96× | live-return | win |
| [minimum-credit](../../challenges/tiers/easy.scm#L57) | scans | linear | 64 | 2965 | 4975 | 0.60× | recursive-summary | no-saving |
| [key-energy](../../challenges/tiers/easy.scm#L60) | queries | linear | 64 | 319588 | 30572 | 10.45× | index | win |
| [key-debts](../../challenges/tiers/easy.scm#L66) | queries | linear | 64 | 230884 | 30572 | 7.55× | index | win |
| [keys-present](../../challenges/tiers/easy.scm#L71) | queries | linear | 64 | 93476 | 28204 | 3.31× | index | win |
| [zip-distance](../../challenges/tiers/easy.scm#L75) | pairs | linear | 96 | 9341 | 14088 | 0.66× | grid | no-saving |
| [is-subsequence](../../challenges/tiers/easy.scm#L80) | pairs | linear | 96 | 5699 | 4350 | 1.31× | single-path | win |
| [first-leaf](../../challenges/tiers/easy.scm#L85) | trees | linear | 64 | 3861 | 6900 | 0.56× | tree | no-saving |
| [reflect-tree](../../challenges/tiers/easy.scm#L88) | trees | linear | 64 | 3221 | — | — | — | declined |
| [broken-bridge](../../challenges/tiers/easy.scm#L91) | choices | linear | 16 | 177219 | 2365 | 74.93× | recursive-summary | win |
| [three-strides](../../challenges/tiers/easy.scm#L96) | choices | linear | 13 | 104910 | 3059 | 34.30× | recursive-summary | win |
| [suffix-votes](../../challenges/tiers/easy.scm#L101) | scans | linear | 64 | 78554 | 8192 | 9.59× | recursive-summary | win |

## New · Medium

| Program | Family | Target | n | Original | Generated | Ratio | Plan | Outcome |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [product-except-self](../../challenges/tiers/medium.scm#L1) | scans | linear | 48 | 44537 | 5466 | 8.15× | live-return | win |
| [fair-cuts](../../challenges/tiers/medium.scm#L8) | scans | linear | 48 | 49835 | 6351 | 7.85× | live-return | win |
| [negative-stretches](../../challenges/tiers/medium.scm#L15) | segments | linear | 48 | 97778 | 13671 | 7.15× | recursive-summary | win |
| [longest-balanced-bits](../../challenges/tiers/medium.scm#L23) | segments | linear | 48 | 116690 | 9807 | 11.90× | endpoints | win |
| [even-square-mass](../../challenges/tiers/medium.scm#L30) | segments | linear | 48 | 87170 | 9469 | 9.21× | live-moments | win |
| [closest-repeat](../../challenges/tiers/medium.scm#L37) | hashing | linear | 48 | 69774 | 14881 | 4.69× | checkpoints | win |
| [prefix-repairs](../../challenges/tiers/medium.scm#L44) | choices | n-log-n | 12 | 487341 | 595127 | 0.82× | refinement | growth-miss |
| [twice-caught](../../challenges/tiers/medium.scm#L52) | neighbors | n-log-n | 64 | 103034 | 28054 | 3.67× | events ★ | win |
| [collision-times](../../challenges/tiers/medium.scm#L60) | neighbors | linear | 64 | 129242 | 15273 | 8.46× | frontier | win |
| [overtake-bill](../../challenges/tiers/medium.scm#L66) | order | n-log-n | 48 | 63866 | 16779 | 3.81× | indexed-view | win |
| [hiring-threshold](../../challenges/tiers/medium.scm#L72) | queries | n-log-n | 64 | 307364 | 18495 | 16.62× | indexed-view | win |
| [matching-runs](../../challenges/tiers/medium.scm#L77) | queries | linear | 64 | 264517 | 23440 | 11.28× | indexed-view | win |
| [no-three](../../challenges/tiers/medium.scm#L84) | choices | linear | 13 | 351876 | 2128 | 165.36× | recursive-summary | win |
| [stair-waiver](../../challenges/tiers/medium.scm#L92) | choices | linear | 12 | 3848 | 3628 | 1.06× | recursive-summary | win |
| [alternating-colors](../../challenges/tiers/medium.scm#L101) | choices | linear | 12 | 77452 | 4552 | 17.01× | indexed-view | win |
| [pair-or-pay](../../challenges/tiers/medium.scm#L108) | choices | linear | 15 | 160731 | 3481 | 46.17× | recursive-summary | win |
| [asymmetric-edit](../../challenges/tiers/medium.scm#L114) | grids | square | 6 | 1377567 | 10938 | 125.94× | grid | win |
| [bounded-weaves](../../challenges/tiers/medium.scm#L121) | grids | square | 8 | 1943251 | 15750 | 123.38× | grid | win |
| [subtree-variance](../../challenges/tiers/medium.scm#L127) | trees | linear | 48 | 192228 | 23276 | 8.26× | tree | win |
| [flip-to-sort](../../challenges/tiers/medium.scm#L138) | trees | linear | 48 | 4851 | — | — | — | declined |

## New · Hard

| Program | Family | Target | n | Original | Generated | Ratio | Plan | Outcome |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [merge-piles](../../challenges/tiers/hard.scm#L1) | intervals | cubic | 7 | 154597 | 86116 | 1.80× | refinement | win |
| [burst-chain](../../challenges/tiers/hard.scm#L11) | intervals | cubic | 6 | 123421 | 92485 | 1.33× | refinement | win |
| [palindrome-pieces](../../challenges/tiers/hard.scm#L23) | intervals | square | 11 | 963334 | 122697 | 7.85× | refinement | win |
| [distinct-words](../../challenges/tiers/hard.scm#L34) | hashing | linear | 18 | 745738 | 5835 | 127.80× | checkpoints | win |
| [bracket-completions](../../challenges/tiers/hard.scm#L42) | choices | square | 14 | 587092 | 17819 | 32.95× | support-strip | win |
| [limited-exchange](../../challenges/tiers/hard.scm#L50) | choices | linear | 17 | 333136 | 8418 | 39.57× | recursive-summary | win |
| [tree-cameras](../../challenges/tiers/hard.scm#L60) | trees | linear | 10 | 408771 | 5482 | 74.57× | tree-modes | win |
| [fork-matching](../../challenges/tiers/hard.scm#L72) | trees | linear | 10 | 56867 | 5157 | 11.03× | tree-modes | win |
| [slice-minima](../../challenges/tiers/hard.scm#L83) | segments | linear | 48 | 68522 | 16402 | 4.18× | grouped-scan | win |
| [shortest-signed](../../challenges/tiers/hard.scm#L89) | segments | linear | 48 | 93198 | 17633 | 5.29× | ordered-region | win |
| [slice-band](../../challenges/tiers/hard.scm#L96) | order | n-log-n | 48 | 105866 | 12647 | 8.37× | endpoints | win |
| [right-ranks](../../challenges/tiers/hard.scm#L103) | order | n-log-n | 48 | 63866 | 9392 | 6.80× | indexed-view | win |
| [weighted-chain](../../challenges/tiers/hard.scm#L108) | order | n-log-n | 12 | 487341 | 1810 | 269.25× | threshold | win |
| [increasing-paths](../../challenges/tiers/hard.scm#L116) | graphs | linear | 14 | 114141 | — | — | — | declined |
| [transpose-edit](../../challenges/tiers/hard.scm#L124) | grids | square | 6 | 1404632 | 12147 | 115.64× | live-rows | win |
| [affine-gaps](../../challenges/tiers/hard.scm#L132) | grids | square | 6 | 1602113 | 23231 | 68.96× | grid-modes | win |
| [common-embeddings](../../challenges/tiers/hard.scm#L142) | grids | square | 6 | 700541 | 8970 | 78.10× | grid | win |
| [rotating-ledgers](../../challenges/tiers/hard.scm#L148) | branches | linear | 10 | 133041 | 4449 | 29.90× | path-summary | win |
| [subset-dispersion](../../challenges/tiers/hard.scm#L156) | branches | linear | 10 | 135107 | 1989 | 67.93× | branches | win |
| [skip-switch](../../challenges/tiers/hard.scm#L163) | branches | linear | 10 | 111558 | 4963 | 22.48× | path-summary | win |

## Legacy · Easy

| Program | Family | Target | n | Original | Generated | Ratio | Plan | Outcome |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [positive-run](../../examples/longest-run.scm#L1) | pilot | linear | 128 | 410202 | 17984 | 22.81× | recursive-summary | win |
| [stair-cost](../../challenges/min-stairs.scm#L1) | pilot | linear | 16 | 199080 | 1728 | 115.21× | recursive-summary | win |
| [climbing](../../challenges/climbing.scm#L1) | pilot | linear | 16 | 157752 | 1568 | 100.61× | recursive-summary | win |
| [diameter](../../examples/tree-diameter.scm#L1) | pilot | linear | 128 | 503066 | 27582 | 18.24× | tree | win |
| [frequency](../../examples/frequency.scm#L1) | pilot | linear | 128 | 891812 | 57636 | 15.47× | index | win |
| [subtotal](../../examples/by-key.scm#L1) | pilot | linear | 128 | 991652 | 59812 | 16.58× | index | win |
| [outside](../../examples/except.scm#L1) | pilot | linear | 128 | 1414052 | 58532 | 24.16× | index | win |
| [mismatches](../../challenges/mismatches.scm#L1) | pilot | linear | 128 | 9640 | 13768 | 0.70× | grid | no-saving |
| [two-sum](../../challenges/two-sum.scm#L1) | pilot | linear | 32 | 23898 | 7552 | 3.16× | membership | win |
| [frog-energy](../../challenges/arena/decisions.scm#L7) | decisions | linear | 15 | 196656 | 5269 | 37.32× | recursive-summary | win |
| [spaced-donations](../../challenges/arena/decisions.scm#L19) | decisions | linear | 17 | 74757 | 3990 | 18.74× | recursive-summary | win |
| [tilings-with-holes](../../challenges/arena/decisions.scm#L24) | decisions | linear | 15 | 148181 | 2372 | 62.47× | recursive-summary | win |
| [single-trade](../../challenges/arena/scans.scm#L1) | scans | linear | 64 | 78746 | 8000 | 9.84× | recursive-summary | win |
| [increasing-run](../../challenges/arena/scans.scm#L5) | scans | linear | 64 | 157210 | 14028 | 11.21× | recursive-summary | win |
| [constant-slices](../../challenges/arena/scans.scm#L10) | scans | linear | 64 | 138490 | 14028 | 9.87× | recursive-summary | win |
| [peak-suffix-mass](../../challenges/arena/scans.scm#L21) | scans | linear | 64 | 77722 | 7360 | 10.56× | recursive-summary | win |
| [visible-buildings](../../challenges/arena/scans.scm#L25) | scans | linear | 64 | 77018 | 7552 | 10.20× | recursive-summary | win |
| [suffix-products](../../challenges/arena/scans.scm#L29) | scans | linear | 64 | 77722 | 7360 | 10.56× | recursive-summary | win |
| [binary-inversions](../../challenges/arena/scans.scm#L38) | scans | linear | 64 | 3162 | 8384 | 0.38× | recursive-summary | no-saving |
| [zip-product](../../challenges/arena/grids.scm#L50) | grids | linear | 96 | 6941 | 10056 | 0.69× | grid | no-saving |
| [balanced-splits](../../challenges/arena/trees.scm#L2) | trees | linear | 48 | 61850 | 9566 | 6.47× | tree | win |
| [tree-tilt](../../challenges/arena/trees.scm#L7) | trees | linear | 48 | 62906 | 12014 | 5.24× | tree | win |
| [height-violations](../../challenges/arena/trees.scm#L39) | trees | linear | 48 | 74330 | 12638 | 5.88× | tree | win |
| [mirror-symmetry](../../challenges/arena/trees.scm#L58) | trees | linear | 64 | 88 | — | — | — | declined |
| [latest-reading](../../challenges/arena/queries.scm#L2) | queries | linear | 64 | 106724 | 29292 | 3.64× | index | win |
| [per-key-high](../../challenges/arena/queries.scm#L5) | queries | linear | 64 | 230244 | 29932 | 7.69× | index | win |
| [parity-by-key](../../challenges/arena/queries.scm#L14) | queries | linear | 64 | 204900 | 28844 | 7.10× | index | win |
| [power-bucket](../../challenges/arena/queries.scm#L18) | queries | linear | 64 | 290324 | 29286 | 9.91× | index | win |
| [first-position](../../challenges/arena/queries.scm#L25) | queries | linear | 64 | 113636 | 28204 | 4.03× | index | win |
| [duplicate-key](../../challenges/arena/pairs.scm#L1) | pairs | linear | 48 | 52250 | 11157 | 4.68× | membership | win |
| [double-exists](../../challenges/arena/pairs.scm#L5) | pairs | linear | 48 | 485 | 12412 | 0.04× | membership | no-saving |
| [gap-three](../../challenges/arena/pairs.scm#L10) | pairs | linear | 48 | 177 | 11503 | 0.02× | membership | no-saving |
| [square-partner](../../challenges/arena/pairs.scm#L16) | pairs | linear | 48 | 70298 | 11495 | 6.12× | membership | win |
| [equal-pair-count](../../challenges/arena/pairs.scm#L21) | pairs | linear | 48 | 63866 | 13930 | 4.58× | threshold | win |
| [zero-sum-pairs](../../challenges/arena/pairs.scm#L25) | pairs | linear | 48 | 64346 | 14084 | 4.57× | threshold | win |
| [distinct-count](../../challenges/arena/pairs.scm#L29) | pairs | linear | 48 | 64490 | 14554 | 4.43× | threshold | win |
| [max-frequency](../../challenges/arena/pairs.scm#L34) | pairs | linear | 48 | 64346 | 14410 | 4.47× | threshold | win |
| [majority-vote](../../challenges/arena/beyond.scm#L31) | beyond | linear | 48 | 197753 | 17400 | 11.37× | indexed-view | win |
| [sliding-max](../../challenges/arena/beyond.scm#L59) | beyond | linear | 64 | 7633 | 4495 | 1.70× | window-registers | win |
| [shop-discounts](../../challenges/arena/neighbors.scm#L3) | neighbors | linear | 64 | 98682 | 15273 | 6.46× | frontier | win |
| [level-changes](../../challenges/arena/neighbors.scm#L17) | neighbors | linear | 64 | 129242 | 15273 | 8.46× | frontier | win |
| [repeat-distance](../../challenges/arena/neighbors.scm#L38) | neighbors | linear | 64 | 123194 | 27673 | 4.45× | events ★ | win |
| [sign-runs](../../challenges/arena/schedules.scm#L30) | schedules | linear | 48 | 4356 | 10540 | 0.41× | recursive-summary | no-saving |
| [equal-sum-splits](../../challenges/arena/schedules.scm#L44) | schedules | linear | 48 | 45552 | 10949 | 4.16× | responses ★ | win |
| [best-day-pair](../../challenges/arena/schedules.scm#L52) | schedules | linear | 48 | 43046 | 9168 | 4.70× | recursive-summary | win |
| [odd-subarray-sum](../../challenges/arena/open.scm#L22) | open | linear | 48 | 81410 | 7539 | 10.80× | live-moments | win |
| [suffix-leaders](../../challenges/arena/open.scm#L63) | open | linear | 48 | 51290 | 10215 | 5.02× | responses ★ | win |

## Legacy · Medium

| Program | Family | Target | n | Original | Generated | Ratio | Plan | Outcome |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [nonadjacent](../../examples/nonadjacent.scm#L1) | pilot | linear | 16 | 199080 | 1728 | 115.21× | recursive-summary | win |
| [trading](../../examples/trades.scm#L1) | pilot | linear | 12 | 380871 | 1552 | 245.41× | recursive-summary | win |
| [max-subarray](../../challenges/max-subarray.scm#L1) | pilot | linear | 128 | 385434 | 17216 | 22.39× | recursive-summary | win |
| [common-subseq](../../examples/common-subsequence.scm#L1) | pilot | square | 8 | 1267627 | 12870 | 98.49× | grid | win |
| [paths](../../examples/lattice-paths.scm#L1) | pilot | square | 8 | 945902 | 11654 | 81.17× | grid | win |
| [deletion-cost](../../challenges/deletion-cost.scm#L1) | pilot | square | 8 | 2881350 | 14886 | 193.56× | grid | win |
| [subtree-sum](../../examples/subtree-sum.scm#L1) | pilot | linear | 128 | 422298 | 25022 | 16.88× | tree | win |
| [subset](../../challenges/subset.scm#L1) | pilot | linear | 10 | 80863 | 1254 | 64.48× | translations | win |
| [decode-digits](../../challenges/arena/decisions.scm#L2) | decisions | linear | 15 | 162745 | 3340 | 48.73× | recursive-summary | win |
| [take-ends-of-pair](../../challenges/arena/decisions.scm#L14) | decisions | linear | 15 | 117776 | 2921 | 40.32× | recursive-summary | win |
| [ticket-cover](../../challenges/arena/decisions.scm#L30) | decisions | linear | 13 | 19021 | 3232 | 5.89× | recursive-summary | win |
| [stone-game-front](../../challenges/arena/decisions.scm#L36) | decisions | linear | 14 | 84063 | 2862 | 29.37× | recursive-summary | win |
| [segment-products](../../challenges/arena/decisions.scm#L41) | decisions | linear | 14 | 84063 | 2862 | 29.37× | recursive-summary | win |
| [split-into-triples](../../challenges/arena/decisions.scm#L46) | decisions | linear | 15 | 142 | 6922 | 0.02× | recursive-summary | no-saving |
| [meal-bundles](../../challenges/arena/decisions.scm#L55) | decisions | linear | 12 | 152465 | 5016 | 30.40× | recursive-summary | win |
| [arithmetic-slices](../../challenges/arena/scans.scm#L15) | scans | linear | 48 | 149783 | 19643 | 7.63× | recursive-summary | win |
| [max-absolute-slice](../../challenges/arena/scans.scm#L33) | scans | linear | 48 | 111967 | 10983 | 10.19× | recursive-summary | win |
| [best-sightseeing](../../challenges/arena/scans.scm#L42) | scans | linear | 64 | 108086 | 11109 | 9.73× | recursive-summary | win |
| [delannoy](../../challenges/arena/grids.scm#L23) | grids | square | 6 | 543251 | 7926 | 68.54× | grid | win |
| [disjoint-paths](../../challenges/arena/grids.scm#L27) | grids | square | 8 | 1286932 | 12870 | 99.99× | grid | win |
| [noncrossing-near](../../challenges/arena/grids.scm#L37) | grids | square | 6 | 812891 | 10266 | 79.18× | grid | win |
| [common-block](../../challenges/arena/grids.scm#L43) | grids | square | 7 | 473515 | 10447 | 45.33× | grid-modes | win |
| [external-path](../../challenges/arena/trees.scm#L14) | trees | linear | 48 | 62378 | 9422 | 6.62× | tree | win |
| [unival-subtrees](../../challenges/arena/trees.scm#L18) | trees | linear | 48 | 122479 | 15432 | 7.94× | tree | win |
| [deepest-leaf-sum](../../challenges/arena/trees.scm#L24) | trees | linear | 48 | 71919 | 8851 | 8.13× | tree | win |
| [subtree-range](../../challenges/arena/trees.scm#L31) | trees | linear | 48 | 123103 | 16056 | 7.67× | tree | win |
| [max-split-product](../../challenges/arena/trees.scm#L46) | trees | linear | 48 | 61706 | 9422 | 6.55× | tree | win |
| [ordered-branches](../../challenges/arena/trees.scm#L51) | trees | linear | 48 | 61855 | 13032 | 4.75× | tree | win |
| [ledger-reset](../../challenges/arena/queries.scm#L9) | queries | linear | 64 | 340610 | 30474 | 11.18× | index | win |
| [mismatch-penalty](../../challenges/arena/queries.scm#L21) | queries | linear | 64 | 338020 | 30572 | 11.06× | index | win |
| [weighted-votes](../../challenges/arena/queries.scm#L29) | queries | linear | 64 | 359268 | 30572 | 11.75× | index | win |
| [rank-requests](../../challenges/arena/queries.scm#L34) | queries | n-log-n | 64 | 224740 | 12367 | 18.17× | threshold | win |
| [nearest-distance](../../challenges/arena/queries.scm#L37) | queries | n-log-n | 64 | 318948 | — | — | — | declined |
| [harmonious-pairs](../../challenges/arena/pairs.scm#L38) | pairs | linear | 48 | 127706 | 16510 | 7.74× | threshold | win |
| [disjoint-sum-pairs](../../challenges/arena/pairs.scm#L44) | pairs | linear | 48 | 64735 | — | — | — | declined |
| [increasing-subsequence](../../challenges/arena/order.scm#L1) | order | n-log-n | 12 | 446391 | 1690 | 264.14× | threshold | win |
| [positive-pair-sum](../../challenges/arena/order.scm#L27) | order | n-log-n | 48 | 64346 | 9303 | 6.92× | threshold | win |
| [range-pairs](../../challenges/arena/order.scm#L36) | order | n-log-n | 48 | 127706 | 11024 | 11.58× | threshold | win |
| [min-removals](../../challenges/arena/order.scm#L43) | order | n-log-n | 11 | 204736 | 5533 | 37.00× | indexed-view | win |
| [next-greater-sum](../../challenges/arena/order.scm#L51) | order | linear | 48 | 52586 | 11308 | 4.65× | frontier | win |
| [target-signs](../../challenges/arena/sums.scm#L1) | sums | square | 10 | 107464 | 37808 | 2.84× | translations | win |
| [exact-change](../../challenges/arena/sums.scm#L7) | sums | linear | 11 | 182232 | 42043 | 4.33× | translations | win |
| [balanced-scales](../../challenges/arena/sums.scm#L14) | sums | square | 10 | 3211 | 30956 | 0.10× | translations | no-saving |
| [two-of-each](../../challenges/arena/sums.scm#L20) | sums | linear | 8 | 469086 | 1598 | 293.55× | translations | win |
| [squared-budget](../../challenges/arena/sums.scm#L27) | sums | linear | 10 | 97231 | 1464 | 66.41× | translations | win |
| [packing-with-fee](../../challenges/arena/sums.scm#L40) | sums | linear | 10 | 91093 | 1454 | 62.65× | translations | win |
| [bounded-knapsack](../../challenges/arena/sums.scm#L47) | sums | linear | 12 | 71031 | 31387 | 2.26× | budget | win |
| [min-partition-gap](../../challenges/arena/sums.scm#L54) | sums | square | 10 | 114632 | 31757 | 3.61× | translations | win |
| [stock-cooldown](../../challenges/arena/states.scm#L1) | states | linear | 13 | 158085 | 2128 | 74.29× | recursive-summary | win |
| [alternating-sum](../../challenges/arena/states.scm#L16) | states | linear | 11 | 178120 | 1538 | 115.81× | recursive-summary | win |
| [one-free-stair](../../challenges/arena/states.scm#L23) | states | linear | 12 | 302560 | 2708 | 111.73× | recursive-summary | win |
| [monotone-flips](../../challenges/arena/states.scm#L32) | states | linear | 48 | 71868 | 6976 | 10.30× | recursive-summary | win |
| [ordered-triples](../../challenges/arena/states.scm#L39) | states | linear | 24 | 25201 | 5516 | 4.57× | recursive-summary | win |
| [paint-houses](../../challenges/arena/states.scm#L47) | states | linear | 10 | 245521 | 4276 | 57.42× | recursive-summary | win |
| [odd-selection](../../challenges/arena/states.scm#L64) | states | linear | 11 | 167893 | 1494 | 112.38× | recursive-summary | win |
| [choose-four](../../challenges/arena/states.scm#L70) | states | linear | 16 | 265533 | 9088 | 29.22× | recursive-summary | win |
| [three-sum](../../challenges/arena/beyond.scm#L2) | beyond | square | 24 | 109667 | 66962 | 1.64× | membership | win |
| [zero-sum-slices](../../challenges/arena/beyond.scm#L16) | beyond | linear | 48 | 83522 | 17694 | 4.72× | moving-index | win |
| [daily-warmer](../../challenges/arena/beyond.scm#L21) | beyond | linear | 48 | 69746 | 11308 | 6.17× | frontier | win |
| [container-water](../../challenges/arena/beyond.scm#L26) | beyond | linear | 48 | 88922 | — | — | — | declined |
| [longest-palindrome](../../challenges/arena/beyond.scm#L39) | beyond | square | 24 | 72582 | 165496 | 0.44× | refinement | no-saving |
| [longest-distinct](../../challenges/arena/beyond.scm#L52) | beyond | linear | 48 | 32584 | — | — | — | declined |
| [next-drop](../../challenges/arena/neighbors.scm#L8) | neighbors | linear | 64 | 92634 | 15084 | 6.14× | frontier | win |
| [peak-wait](../../challenges/arena/neighbors.scm#L12) | neighbors | linear | 64 | 129242 | 15273 | 8.46× | frontier | win |
| [barrier-area](../../challenges/arena/neighbors.scm#L22) | neighbors | linear | 64 | 123194 | 15084 | 8.17× | frontier | win |
| [recovery-cost](../../challenges/arena/neighbors.scm#L28) | neighbors | linear | 64 | 123194 | 15084 | 8.17× | frontier | win |
| [next-ceiling](../../challenges/arena/neighbors.scm#L33) | neighbors | linear | 64 | 130938 | 16659 | 7.86× | frontier | win |
| [threshold-jump](../../challenges/arena/neighbors.scm#L43) | neighbors | n-log-n | 64 | 112794 | 28374 | 3.98× | events ★ | win |
| [skip-one-practice](../../challenges/arena/schedules.scm#L1) | schedules | linear | 12 | 44636 | 1672 | 26.70× | recursive-summary | win |
| [bandwidth-blocks](../../challenges/arena/schedules.scm#L8) | schedules | linear | 14 | 90153 | 2992 | 30.13× | recursive-summary | win |
| [even-run-tilings](../../challenges/arena/schedules.scm#L13) | schedules | linear | 15 | 23313 | 8957 | 2.60× | recursive-summary | win |
| [three-colour-runs](../../challenges/arena/schedules.scm#L21) | schedules | linear | 10 | 256268 | 4546 | 56.37× | recursive-summary | win |
| [budgeted-replacements](../../challenges/arena/schedules.scm#L59) | schedules | linear | 18 | 4115 | 4580 | 0.90× | recursive-summary | no-saving |
| [pair-removal](../../challenges/arena/schedules.scm#L66) | schedules | linear | 14 | 125214 | 3272 | 38.27× | recursive-summary | win |
| [prime-gap-pairs](../../challenges/arena/combinations.scm#L9) | combinations | linear | 48 | 253370 | 20518 | 12.35× | threshold | win |
| [longest-step-chain](../../challenges/arena/combinations.scm#L18) | combinations | linear | 12 | 4200 | 3379 | 1.24× | threshold | win |
| [affine-subarrays](../../challenges/arena/combinations.scm#L34) | combinations | linear | 48 | 95282 | 18503 | 5.15× | moving-index | win |
| [alignment-count](../../challenges/arena/combinations.scm#L41) | combinations | square | 6 | 101562 | 8178 | 12.42× | grid | win |
| [least-crossing](../../challenges/arena/combinations.scm#L47) | combinations | square | 7 | 452924 | 12294 | 36.84× | grid | win |
| [match-multiplicity](../../challenges/arena/combinations.scm#L53) | combinations | square | 6 | 700541 | 8970 | 78.10× | grid | win |
| [reward-below](../../challenges/arena/combinations.scm#L58) | combinations | n-log-n | 48 | 154452 | 10467 | 14.76× | indexed-view | win |
| [per-key-streak](../../challenges/arena/combinations.scm#L61) | combinations | linear | 48 | 130826 | 22836 | 5.73× | index | win |
| [shortest-cover](../../challenges/arena/open.scm#L8) | open | linear | 48 | 20487 | 20068 | 1.02× | ordered-region | win |
| [stock-span](../../challenges/arena/open.scm#L15) | open | linear | 48 | 4471 | 17986 | 0.25× | events ★ | no-saving |
| [longest-zigzag](../../challenges/arena/open.scm#L28) | open | linear | 48 | 10644 | 8798 | 1.21× | tree-modes | win |
| [subtree-means](../../challenges/arena/open.scm#L44) | open | linear | 48 | 120943 | 15432 | 7.84× | tree | win |
| [max-window-sum](../../challenges/arena/open.scm#L54) | open | linear | 48 | 63152 | 4609 | 13.70× | rolling-fold | win |
| [increasing-triplet](../../challenges/arena/open.scm#L68) | open | linear | 18 | 1603 | 219 | 7.32× | simulation | win |

## Legacy · Hard

| Program | Family | Target | n | Original | Generated | Ratio | Plan | Outcome |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| [edit-distance](../../examples/edit-distance.scm#L1) | pilot | square | 7 | 6182832 | 11755 | 525.97× | grid | win |
| [subseq-count](../../challenges/subsequences.scm#L1) | pilot | square | 7 | 1049010 | 18965 | 55.31× | grid | win |
| [inversions](../../challenges/inversions.scm#L1) | pilot | n-log-n | 32 | 28762 | 3850 | 7.47× | threshold | win |
| [shortest-supersequence](../../challenges/arena/grids.scm#L1) | grids | square | 8 | 2262897 | 13510 | 167.50× | grid | win |
| [wildcard-match](../../challenges/arena/grids.scm#L6) | grids | square | 8 | 1104 | 11542 | 0.10× | grid | no-saving |
| [time-warp](../../challenges/arena/grids.scm#L12) | grids | square | 6 | 786485 | 9798 | 80.27× | grid | win |
| [dot-subsequences](../../challenges/arena/grids.scm#L18) | grids | square | 6 | 687059 | 8862 | 77.53× | grid | win |
| [line-alignment](../../challenges/arena/grids.scm#L32) | grids | square | 6 | 1315229 | 9810 | 134.07× | grid | win |
| [decreasing-weight](../../challenges/arena/order.scm#L8) | order | n-log-n | 12 | 413631 | 1690 | 244.75× | threshold | win |
| [increasing-count](../../challenges/arena/order.scm#L15) | order | n-log-n | 12 | 389061 | 1690 | 230.21× | threshold | win |
| [reverse-pairs](../../challenges/arena/order.scm#L22) | order | n-log-n | 48 | 75146 | 9303 | 8.08× | threshold | win |
| [discounted-pairs](../../challenges/arena/order.scm#L31) | order | n-log-n | 48 | 70634 | 8854 | 7.98× | threshold | win |
| [right-smaller-max](../../challenges/arena/order.scm#L55) | order | n-log-n | 48 | 63866 | 8854 | 7.21× | threshold | win |
| [ternary-signed-count](../../challenges/arena/sums.scm#L33) | sums | square | 7 | 167278 | 49939 | 3.35× | translations | win |
| [target-cardinality](../../challenges/arena/sums.scm#L60) | sums | linear | 10 | 115833 | 17160 | 6.75× | support-box | win |
| [two-transactions](../../challenges/arena/states.scm#L9) | states | linear | 18 | 480909 | 5209 | 92.32× | recursive-summary | win |
| [single-deletion](../../challenges/arena/states.scm#L57) | states | linear | 36 | 558344 | 7899 | 70.69× | recursive-summary | win |
| [histogram](../../challenges/arena/beyond.scm#L9) | beyond | linear | 48 | 109634 | 16882 | 6.49× | grouped-scan | win |
| [trapped-rain](../../challenges/arena/beyond.scm#L45) | beyond | linear | 48 | 47225 | 6426 | 7.35× | live-return | win |
| [second-greater](../../challenges/arena/neighbors.scm#L48) | neighbors | n-log-n | 64 | 103034 | 28054 | 3.67× | events ★ | win |
| [inventory-cycle](../../challenges/arena/schedules.scm#L35) | schedules | linear | 10 | 580965 | 2257 | 257.41× | recursive-summary | win |
| [dice-parity](../../challenges/arena/combinations.scm#L1) | combinations | linear | 11 | 14437448 | 53544 | 269.64× | translations | win |
| [exact-segments](../../challenges/arena/combinations.scm#L27) | combinations | linear | 48 | 102578 | 20556 | 4.99× | endpoints | win |
| [four-sum](../../challenges/arena/open.scm#L2) | open | square | 14 | 170105 | 351760 | 0.48× | refinement | no-saving |
| [sum-leaf-distances](../../challenges/arena/open.scm#L34) | open | linear | 48 | 1127775 | 20664 | 54.58× | tree | win |
