# Unseen case notes

All 16 case terms checked at type Nat → Nat with the frozen core checker on
kbld.uk. The plain interpreter agreed with their Scheme oracles at all seven
inputs. The author ran no specialization or performance measurements.

## Case behavior and oracle costs

| Case | Program | Handwritten oracle |
| --- | --- | --- |
| alternating-checksum | Right-folds a list of modular square residues with positional weights. | Streams the values into the checksum and avoids the list. |
| even-list-length | Filters the naturals from 1 through n and counts the survivors. | Uses the closed form ⌊n/2⌋. |
| adjacent-rise-count | Builds a right-fold continuation that counts adjacent rises in build order, with a sentinel at the end. | Streams the same comparisons and avoids the list and continuation. |
| flatten-weighted-groups | Builds groups of varying length and sums the squares of all members. | Multiplies each squared value by its multiplicity and skips individual members. |
| divisible-grid | Counts ordered pairs in the positive n-by-n grid whose sum is divisible by seven. | Uses two quotient calculations per row and skips the inner traversal. |
| modular-power-sum | Sums i to the power i for i from 1 through n, modulo 89. | Computes modular powers by repeated squaring. |
| growing-parity-rows | Runs short nested rounds with a parity-dependent update and carries state between rows. | Uses the same nested updates. |
| pairwise-distance | Sums the distances between all unordered pairs of positions from 0 through n−1. | Uses the closed form n(n−1)(n+1)/6. |
| reverse-list-fingerprint | Reverses a list with a right fold returning a list transformer, then computes an order-sensitive fingerprint. | Streams the input in the needed order without building either list. |
| histogram-collisions | Builds a histogram function by folding a list, then sums squared bucket counts, including self-pairs. | Updates an array in one pass and traverses the buckets once. |
| suffix-sum-energy | Builds a list of suffix sums, then sums their squares modulo 109. | Streams suffix sums without building or repeatedly traversing the list. |
| interleaved-odd-positions | Interleaves each value with its square, then sums the elements at zero-based odd positions. | Sums the squares directly and skips building and traversing the interleaved list. |
| arithmetic-tape | Executes arithmetic commands that add, multiply or square the accumulator modulo 97. | Generates the same commands as needed and dispatches with Scheme `case`. |
| register-tape | Executes add, swap and increment commands on two four-bit registers encoded by their residues modulo 16 and 17. | Holds the registers separately and encodes them once at the end, avoiding per-command packing and unpacking. |
| postfix-window | Executes a bounded two-slot postfix machine whose instructions carry a literal and replace one or both slots. | Carries the slots directly and generates instructions without allocating a tape. |
| expression-algebra | Builds a Church-encoded expression and interprets literals and two different binary operators with an algebra. | Builds an explicit tagged tree and visits each node once. |
