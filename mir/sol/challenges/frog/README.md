# Frog Energy

[frog.rt](frog.rt) ports the original arena's `frog-energy` to a borrowed
`&[u64]` input. It walks the slice backward and keeps the optima for the
next two suffixes. The last stone costs zero. On the penultimate stone
the only legal move is one step. Earlier stones compare both candidates.
The scan takes linear time and constant extra space.

The result and candidate sums use `u128`. The absolute difference of
two `u64` heights fits in `u64`. On the tested 64-bit target a slice has
at most `2^64 - 1` elements. Each suffix candidate represents a route
with at most that many jumps, so even the conservative bound
`(2^64 - 1)^2` fits in `u128`. This preserves the arena's exact result
when a losing candidate exceeds `u64::MAX` and when the optimum itself
exceeds it.

From the Mixie root, run

```sh
python3 -B mir/sol/challenges/frog/check.py
```

The runner compiles the library and a separate caller with production
Rattle and runs the caller in the MIR interpreter. The expected values
come from Chez evaluating the original definition in
[challenges/arena/decisions.scm](../../../../challenges/arena/decisions.scm).
It compares all 21,845 lists of length zero through seven over
`{0, 1, 4, 9}` and the seven explicit examples from the
[frog oracle](../../frog-oracle/fixture.json). Those examples cover ties,
descending values and the three u64 boundary cases. The build uses
`.tools/rattle` by default, with a `RATTLE_BIN` override, and the core
sources from the sibling Rattle checkout.

[Scan.antt](src/Scan.antt) models the two rolling costs over natural
heights. `scan-correct` shows they equal the specification on the current
suffix and on its tail. `scan-optimal` applies the existing complete-route
proof to the first cost. `candidate-bounds` checks that both candidate
sums fit in `u128` for word heights and a 64-bit slice length. Both AnTT
kernels checked these claims with no axioms.

```sh
work=$(mktemp -d)
export ANTT_CACHE_DIR="$work"
tools="$PWD/../rattle/antt/target/release"
"$tools/antt" check -j 3 mir/sol/challenges/frog/src
"$tools/antt-core" --kernel both --allow-native-ext nat,char,string -j 3 \
    --show FrogScan.Scan.scan-correct --show FrogScan.Scan.scan-optimal \
    --show FrogScan.Scan.candidate-bounds "$work"
```

## Production proof status

The MIR test compiles and executes the annotated Rattle source, and the
AnTT checks prove the mathematical rolling-state model. The link between
them still needs a production source theorem. In particular, the
generated obligations must establish that indexing and accumulator
updates preserve the suffix invariant, and that each arithmetic operation
is safe under that invariant. The standalone model does not discharge
those generated obligations.

`prove.py --trial` builds the core and frog contracts and tries the
source theorem with the candidate invariant in
[proofs/Invariants.antt](proofs/Invariants.antt). From the Mixie root,
choose a scratch directory with room for the core contract cache.

```sh
mkdir -p out/frog-proof-tmp
TMPDIR="$PWD/out/frog-proof-tmp" \
    PATH="$PWD/../rattle/antt/target/release:$PATH" \
    python3 -B mir/sol/challenges/frog/prove.py --trial --work-dir out/frog-proof-tmp/run
```
