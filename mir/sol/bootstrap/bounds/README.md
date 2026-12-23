# Graph-pass resource bounds

[optimizer.rt](../selfapply/optimizer.rt) accepts a validated graph request
`[3, fixed, fuel, ...image]` under a nonzero policy. Let `W` be the image
length in 64-bit words, `N` the number of entry records, and `R` the number
of PCs reachable from PC 0 after the comparison and branch rewrites.
The image includes a six-word header, `4N` control words, and the packed
linked payload. The pass reads the records in place in the staged image
and copies the payload without interpreting it.

| Resource | Bound for an admitted graph request |
|---|---|
| Input length | `W + 3` words |
| Output | At least `W` words of capacity. Success publishes exactly `W` words. |
| Staging | At least `W` words of capacity. |
| Scratch | At least `2N` words of capacity. The first `N` entries are marks and the next `N` are stack slots. |
| Memo, bindings, facts | The graph arm accesses none of these buffers. |
| Fuel | Exactly `2W + R` is necessary and sufficient once the other guards pass. `2W + N` always suffices. |

The pass charges `W` fuel up front for copying into staging, then one
per stack pop, and requires another `W` before the output copy. It does
five length-`N` scans for mark initialization, explicit jump target
marking, rewriting, mark reset, and pruning. Those scans are outside
the fuel charges. A popped PC inspects at most two successors. The pass
marks each PC before putting it on the stack, so each marked PC is on
the stack or has already been processed, and no PC enters twice. If a
pop starts with `P` processed and `Q` pending, and discovers `A` new
PCs, then `P + Q + A ≤ N`. Its writes to the pending stack use indices
`N + Q - 1 + i` for `0 ≤ i < A`. This includes the case where both
branch edges name the same target, since the second edge checks the
mark after the first. The resulting loop work is bounded by
`O(W + N + R)`, counting the two copy loops, record scans, and graph
traversal. The logical graph fuel counts neither host instructions
nor the cost of Python validation or dispatch.

Policy zero returns status 5 before parsing. On the graph path, short
framing, an invalid count, or a mismatched fixed binding returns status
1 before capacity checks. Insufficient output or staging returns 3
before scratch or fuel is examined. Insufficient scratch, initial-copy
fuel, walk fuel, or publication fuel returns 6. Every returned error
has a zero written count and leaves output unchanged. Staging and scratch
can already have been written when the walk or publication runs out of
fuel. The checked request boundary validates the full packed image.
The raw graph arm checks the minimum header and record-table lengths,
and relies on the checked boundary for the payload extent and
validity of targets.

[Bounds.antt](Bounds.antt) proves the stack and record index inequalities,
fuel equivalence, the one-short publication bound, and the worst-case fuel
bound. The proofs use the stated graph and traversal invariants as premises.
The argument that the Rattle implementation preserves those invariants
is by source inspection. The checks below execute the actual native
driver and imported S1.

Run from the Mixie root after building the
[self-application stages](../selfapply/README.md) and
[stock verifier](../../../DIRECT.md).

```sh
mkdir -p out/bounds3/tmp
TMPDIR="$PWD/out/bounds3/tmp" python3 -B mir/sol/bootstrap/bounds/check.py out/sw3
```

The check independently computes reachability for the policy-1 request
that specializes S0, then gives the native driver and imported S1
exact fuel and requires byte equality with S1. It also checks one short
of the copy, traversal, and publication thresholds. Independent
imported buffer sizes isolate the output, staging, and scratch guards.
The raw driver and raw imported entry receive truncated headers and
record tables. The checked imported path rejects a truncated linked
payload. The imported calls verify the complete output buffer, including
the untouched tail on success and all words on failure.

Elaborate the proof in a standalone project and replay both stock kernels.

```sh
mkdir -p out/bounds3/proof/src
cp mir/sol/bootstrap/bounds/Bounds.antt out/bounds3/proof/src/Lib.antt
cat > out/bounds3/proof/antt-project.json <<'EOF'
{"name":"GraphBounds","native-extensions":["nat"]}
EOF
(
  cd out/bounds3/proof
  TMPDIR="$PWD/../tmp" ANTT_CACHE_DIR="$PWD/../cache" \
    ../../../../rattle/antt/target/release/antt check src
)
out/direct/stock --kernel both --allow-native-ext nat -j 3 out/bounds3/cache
```
