# Frozen challenge protocol

The compiler is frozen at dc77dd44d042ab58ea3014465f3e5d54aff0856b.
The examples were written against the documented syntax. Kernels must
accept the source fixture on its own as well as the generated modules.

The two supported folds test weighted subsets of list positions. A
subset weighs the product of its chosen element values, with the empty
product equal to one. The first fold sums all subset weights. The second
sums only nonempty subset weights. Compute the oracle by enumerating
subsets by index, evaluating their products, and adding their weights.
This also covers repeated values and zero weights. The first fold uses
width 3 and the second width 4. For each width check lengths 0, 1, w-1,
w, w+1, 2w, and 2w+1 using prefixes of [2,0,1,1,0,1,1,1,1].
Require both kernels to check concrete equalities to oracle numerals and
the generated all-input laws. Change the first generated step coefficient
in the first supported case and require both kernels to reject the
result with the original proof. The valid double-count fold should be
reported as unsupported and returned byte-for-byte unchanged because it
has two recursive applications. Record all generation and checking attempts.
