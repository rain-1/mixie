# Public Mini-AnTT corpus

Run `scheme --script mini-antt/corpus/test.ss` from the repository root.
Loading `mini-antt/corpus/cases.ss` defines `corpus-cases`, whose rows contain a
stable symbol ID, family, surface expression, input list, and handwritten
Scheme oracle. Every expression checks as a closed unary Nat function.

| Family | Coverage |
| --- | --- |
| Arithmetic | Dynamic divisors, zero divisors, exact integers above machine-word range |
| Recursion | Index-sensitive accumulation and exponential growth |
| Higher order | Function-valued recursion, closure capture, universe instantiation |
| Indexed | Dependent vector construction, discarded prefixes, required prefixes, zero iterations |

The test compares each interpreter, raw Mixie, lowered, and demand-optimized
result with the case oracle. It checks that duplicate IDs and false expectations
are rejected. This is a fixed public development suite.
