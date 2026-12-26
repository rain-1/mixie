# Theorem 8 interface

RIV-127 states the specialization theorem for the linked MIR producer `S` at
reviewed revision `c42132c`. The replay reconstructs `linked-S` in AnTT from all
6,759 little-endian words in `futamura/stages.json.xz`. The packed bytes must
have SHA-256 `b123d384fbe714d82b7e675e69585b4f89b07356185c8312b596b3a115d6b560`.
The theorem's direct call uses dispatch tag 1 of that image. The artifact and
entry construction are reviewed in [producer7](../producer7/PROOF.md).

[The AnTT interface](Interface.antt) quantifies over every valid word-only B1
subject and exact vector of word bindings in the producer's template domain.
It requires a nonempty image of at most 1,024 words, at most 32 bindings,
register and operand bounds, and in-range successors. Self-edges and backward
edges are allowed. The start and end of an invocation are related through a
finite sequence of raw linked-machine steps. A raw successful return has status
zero and supplies the machine's reported count and actual output buffer.
The claim is partial correctness for that return, with separate input, output
and work regions and the caller's machine execution budget.

The result supplies a target `T` and proves that the count and returned prefix
are exactly a single-variant packet with the source image, its word bindings,
and the encoded `T`. For every dynamic input, initial arena, read and write
span, and dynamic fuel budget, `Observations` equates the checked results of
`T` and the source. This includes status, number of writes, returned word and
the entire arena. Source and target evaluation use the same embedded bindings.
The proof recurs on machine analysis iterations and later on dynamic fuel.

## Proof obligations

`theorem-eight` typechecks with explicit `MachineModel` and `MachinePremises`
parameters. Its proof extracts the worklist trace from the raw success witness,
derives stability and entry inclusion by induction, then uses the publication
facts and [Simulation.antt](../producer7/Simulation.antt) for observations.
The first-part proof starts from clean dead rows. Subsequent steps use row
growth, unchanged clean rows, clearing only on a pop, and transfer coverage
for that pop. The empty queue discharge applies to the actual final rows
identified by `exit-from-run`.

These are the owners of the concrete instantiation and related results.

| Issue | Obligation and interface |
| --- | --- |
| RIV-128 | Decode and install the exact packed `linked-S`, with its dispatch entry and linked functions. |
| RIV-129 | Define operational `State` and `Step`, entry/return semantics, and connect `RawSteps` to the executed instruction sequence. |
| RIV-130 | Justify `Separated` and heap facts for disjoint live allocations, valid addresses, reads, writes and frames. |
| RIV-131 | Relate `Enter` and `Return` and the raw steps to actual nested call/return, imported core effects and the top-level result. |
| RIV-132 | Give kernel-checkable certificates for local machine facts from the installed instructions. |
| RIV-133 | Show the certificate sites and path splits cover the actual segments used in the chain, including success exits and all feasible branches. |
| RIV-134 | Derive the exact request and `InitialRows` from machine preparation and initialization. |
| RIV-135 | Prove local merge preserves and grows membership, with correct change indications including aliasing on self-edges. Feed `WorkIteration.grows` and `clean-unchanged`. |
| RIV-136 | Derive the actual successful successor coverage in `WorkIteration.propagates`, including guarded overflow, load values and both unknown branch arms. |
| RIV-137 | Prove `exit-from-run` by extracting raw iterations, the only-pop-clears fact and the final zero-pending discharge. |
| RIV-138 | Prove `publication-from-run`, using actual append and copy steps to obtain count, packet bytes and local instruction rewrite facts for those exact exit rows. |
| RIV-139 | Prove the graph optimizer's dispatch rewrites and reachability treatment for the packed producer. |
| RIV-140 | Prove installation and execution of generated graph closures with the fixed tags and exact bound operands. |
| RIV-141 | Discharge the remaining premises for linked MIR and compose the direct, compiler and generator laws on successful runs. |
| RIV-142 | Establish source lowering correspondence for the covered stages and transport the linked MIR result to source execution. |
| RIV-143 | Establish backend and native execution correspondence for transport to the executable. |

The two kernels check the composition against these typed obligations with
zero axiom dependencies. Concrete machine decoding, local certificates, raw
trace extraction and publication remain obligations here. The `producer7`
solver checks and manual arguments record existing evidence for them. The
interface leaves compiler transport and generated graph laws with their owners.

## Connection to the recovered instruction table

[Linked.antt](Linked.antt) proves that each word fits in 64 bits and
that serializing the exact list used by the theorem in little-endian order
yields the 54,072 bytes of [InstrTable](../instrtable/README.md).
Applying its binding theorem identifies the decoded producer table.
The replay changes one word after the digest check to test this equality.
This bridges the two representations. Instantiating MachineModel with
the transition and heap implementations remains separate work.

## Replay

From the repository root with the pinned sibling Rattle checkout described in
[the workflow](../../../WORKFLOW.md), run

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir -p out/expanded/temp out/front-native-cache
export TMPDIR="$PWD/out/expanded/temp"
export ANTT_CACHE_DIR="$PWD/out/front-native-cache"
python3 -B mir/sol/bootstrap/theorem8/replay.py
```

The replay uses the [producer7 kernel setup](../producer7/kernel.py) and a
fresh per-run cache for the composed library. The [consumer probes](Audit.antt)
check the theorem boundary and require positive self-cycle and backward-edge
fixtures. The replay then checks four well-typed weakened theorem declarations
in isolation and requires each to fail the original consumer ascription.
The added premises are validated output, equal execution trees, solver truth,
and a supplied stable trace. Use `--no-controls` to run the positive check alone.
