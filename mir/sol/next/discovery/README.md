# Discovering inversion counting · RIV-68

The recognizer reads [the repository's inversion challenge](../../../../challenges/inversions.scm) and proposes a merge-based count. The challenge visits every pair in the list. The proposal counts inversions during merge sort, using a private vector and one scratch vector.

Run from the repository root with Python 3.10+ and Chez Scheme. The script uses the locally unpacked Chez toolchain when present and otherwise calls `chezscheme` on PATH.

```sh
python3 -B mir/sol/next/discovery/check.py
python3 -B mir/sol/next/discovery/check.py --propose challenges/inversions.scm
```

The second command prints a standalone Scheme candidate whose entry is `discovered-count`. A source outside the supported pattern returns exit status 1.

## What the detector sees

The source must contain two function definitions in one `begin`. A two-argument helper counts the elements in its remaining list that are strictly below a fixed pivot. A one-argument entry applies that helper to the tail with the head as pivot, then adds a recursive count of the tail. The detector checks the empty cases, exact comparison direction, list traversal, and bindings. It accepts renamed functions and parameters and either definition order. The recognized subset assumes standard Scheme primitive bindings.

The check runs the original challenge, an independently renamed and reordered version, and the emitted candidate in Chez Scheme against a direct index-pair count. It covers every list through length seven over `{-1, 0, 1}`, monotone lists of length 256, and 100-digit-scale integers with ties. Rejection cases include equality-based counting, a non-strict comparison, reversed comparison, altered recursion, shadowing, and extra forms.

## Argument and remaining proof

For a proper list of exact integers, the helper's count follows by induction on its input list. The source entry counts each pair of indices `i < j` with `xs[i] > xs[j]` once, during the visit to index `i`.

For the candidate, the recursive sort returns both the sorted interval and the count of inversions internal to it. While merging, each emitted right element smaller than the current left element contributes exactly the number of unconsumed left elements. Each emitted left element is no larger than any unconsumed right element, so it adds no cross-half inversion. Taking the left element first on equality preserves the strict comparison. The halves and the cross-half pairs partition the original pairs. Each merge takes linear work in its interval length, giving O(n log n) vector operations and comparisons, O(n) auxiliary vector space, and O(log n) recursive depth. This accounts for operations on integers. For arbitrary-size inputs the cost of each numeric operation also depends on operand bit length.

The argument still needs a machine-checked link from the matched source and its lexical environment to the pair-count specification, and a proof of the residual against that specification. A MIR implementation would also need a checked correspondence for list-to-vector conversion, bounds, private mutation and scratch allocation, plus exact-integer representation or a justified range bound for the input values and the count. The current result is an executable Scheme proposal and finite differential check. It has no installation path in the MIR optimizer.
