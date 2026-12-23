# Checked Rattle specialization

Run from the root with the [pinned Rattle toolchain](../../../WORKFLOW.md).
The full run rebuilds the native driver and MIR, checks the sealed stages
against the reviewed [artifact bundle](../futamura/README.md), then checks
the certificates in both stock AnTT kernels.

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir -p out/expanded/temp
export TMPDIR="$PWD/out/expanded/temp"
make -C mir source-law
```

To specialize a fresh input using the resulting driver, pass an interpreter
image and a file of static words, both little-endian u64. The output path
must be new. For example, to reproduce the first accumulator target, run

```sh
run="out/sw4/$(cat out/sw4/latest.txt)"
dest=$(mktemp -d "$TMPDIR/checked.XXXXXXXX")
python3 -B mir/sol/bootstrap/checked5/specialize.py \
    "$run/acc" "$run/acc_0_program" "$dest/target"
cmp "$dest/target" "$run/acc_0_third"
```

## Acceptance and theorem

[The checked entry](specialize.py) accepts forward-only, call-free B1
programs with every static slot bound to a word. The Rattle template
limits images to 1,024 words and 32 slots. It invokes the existing
[projection driver](../futamura/driver.rt), decodes the single linked
variant, and independently [validates](../validate5/translation.py)
the exact issued request and rewrites. A failure at any step prevents
publication. The underlying diagnostic driver remains available separately.

[Packet.antt](Packet.antt) uses the same instruction values for encoding
and execution. Each generated certificate proves all of the following.

1. Encoding the source with the given bindings reconstructs the exact
   request, including the step and variant budgets.
2. Encoding the result with that request reconstructs every returned word.
3. All control edges in both programs advance and stay within the code.
4. For every dynamic register input the two symbolic execution trees are
   equal. Independent arbitrary continuations at the expansion limit
   prevent a common cutoff from masking a difference.

The kernels discharge those obligations by reduction on each concrete
packet. The general `specialization-law` theorem maps the tree equality
through the [B1 observer](../law5/Semantics.antt). Thus for every runtime
fuel budget, dynamic input, initial memory and pair of spans in the model,
the certified target and bound interpreter agree on status, return value,
output count and complete final memory. Staged writes commit only on return.
A second translation in [law5](../law5/README.md) directly builds per-PC
continuations for the same six programs.

## What was checked

The [projection replay](../compose5/README.md) transports the packet law
through the actual compiler and target identities for six client programs.
Its 100 audited claims include the 12 second and third projection behavior
equations. [replay.py](replay.py) additionally invokes the checked entry
on a new six-instruction program with a static branch, checked addition
and emission. Negative controls include a changed packet literal after
decoding, wrong branch destination, wrong emitted register and backward edge.

The kernels use the native natural-number extension. The [audit](../audit5/README.md)
sets out the remaining trust in the host, operational semantics and resource
checks. The law holds for each accepted certificate. Proving every successful
execution of the unguarded Rattle optimizer produces such a result remains
open. Other open work includes mechanizing the B1 evaluator connection
and instantiating graph simulation for the full execution machine.
