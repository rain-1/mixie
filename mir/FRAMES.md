# The analyzer's frame operations in Rattle MIR

When Mixie revisits a loop, it asks whether the back edge invalidates
anything it assumed at the header. The executable analyzer answers with
one word. A mistaken zero could cause the optimizer to accept a rewrite
that is valid only on the first iteration.

[FrameOps.verified](src/FrameOps.antt) proves the contracts of the three
frame routines in [analyze.word](mvp/analyze.word). The theorem quantifies
over all initialized arenas and all appropriately placed inputs satisfying
the contracts. The generated analyzer tables supply the actual MIR bodies
through three definitionally checked lookups.

## What the proof says

Write `Rep(m,d,X)` for a frame at word index `d` in arena `m` representing
abstract state `X`. For two operations on frames, each frame must fit
completely in the 65,536-word arena and the frames must be disjoint.
Either ordering is allowed. All effects below refer to a successful return.

| MIR routine | Input | Return | Memory guarantee |
| --- | --- | --- | --- |
| 3 · `clear(d,arg)` | Any frame contents and any u64 argument | `d` | Reachable with no facts. Only offsets 0 through 63 may change. |
| 4 · `clone(d,s)` | `Rep(m,s,Y)` | `d` | All 128 destination words equal the original source words, including ignored ones. The destination represents Y. |
| 5 · `merge(d,s)` | `Rep(m,d,X)` and `Rep(m,s,Y)` | `0` if `below Y X`, otherwise `1` | The destination represents `join X Y`. |

Every word outside the stated destination region is preserved. For clone
and merge the source still represents Y. [FrameArena.physical](src/FrameArena.antt)
lifts preservation of words to equality of actual Rattle memory loads.
The raw copy theorem [FrameCopy.clone](src/FrameCopy.antt) needs no
interpretation of the source at all.

`below Y X` checks whether Y supplies every fact required by X. In
particular, Y may have **more** facts than X. Zero therefore permits
extra information on the back edge. [FrameJoin.stable](src/FrameJoin.antt)
turns zero into the logical implication that any locals satisfying Y
satisfy X. The other obligation on a loop header, that the entry state
satisfies it, still has to be maintained by the solver.

## Representation and proof plan

1. **Relate bytes to locals.** [FrameArena](src/FrameArena.antt) pairs
   Rattle bytes with their u64 view. The block starts at byte address
   65,536, with word `i` at address `65536 + 8*i`. Every store updates
   both views and preserves the encoding. [FrameRep.valid](src/FrameRep.antt)
   proves, for every represented X and every Rattle local map L, that
   reading the dense frame gives exactly the predicate `AIState.Valid X L`.
2. **Prove the scans.** [FrameRules](src/FrameRules.antt) derives rules
   for assignments, masking, loads, stores, conditional branches, loop
   steps, exits and calls from Rattle's denotation. Induction on the
   remaining count proves initialization and copying. The bounds prove
   that masking an address with 65,535 preserves it.
3. **Prove the live join.** [FrameSweep](src/FrameSweep.antt) records
   the untouched region, the retained and discarded flags, and both
   directions of the zero test for a suffix of the loop.
   [FrameMerge](src/FrameMerge.antt) proves those properties of the
   generated MIR, following the unequal-payload and unknown-source
   branches separately. A dead source returns zero immediately. A dead
   destination with a live source invokes clone and returns one.
4. **Recover the reference result.** [FrameFacts](src/FrameFacts.antt)
   connects pointwise agreement to the reference list operations
   `common` and `subset`. [FrameJoin.correct](src/FrameJoin.antt)
   then proves the state, return value and memory guarantees together.
5. **Compose and link.** [FrameChecks.twice](src/FrameChecks.antt)
   passes the actual output arena of one merge to another. Keeping the
   same source always yields zero on the second call. A new execution
   of a loop body may produce a different source.

| Word offset | Meaning |
| --- | --- |
| 0 | Zero means unreachable. One means reachable. |
| 1 through 63 | Validity flags, one per local |
| 64 | Unused |
| 65 through 127 | Payload for local `i` at `64 + i` |

Live environments have distinct local indices in 1 through 63. Local 3
is Boolean, encoded as 1 for true and 2 for false. Other known locals
hold u64 words, including zero and the maximum u64. An invalid slot may
have **any payload**. An unreachable frame constrains only offset zero.

## A case where comparing payloads alone fails

The generated `frame-example` proof starts with every word set to the
maximum u64. It clears the frame at 16,400 and clones it to 16,528.
The fixture then sets only the destination's validity bit for local 63
with a proved arena store. Both payloads are still identical.

| Operation | Destination fact for local 63 | Source fact | Result |
| --- | --- | --- | --- |
| First merge | Known maximum u64 → unknown | Unknown | 1 |
| Second merge | Unknown → unknown | Unknown | 0 |

The first merge discards a fact because the source lacks it. The second
merge uses the first call's returned memory. Both calls have machine
execution witnesses. The fixture store is test setup.

## Reproduction and limits

Run these commands from the repository root with the [MIR tools](README.md#reproduce).

```sh
make -C mir verify
make -C mir abstract-test
make -C mir reflect-test
```

Look for `frame-links`, `frame-contracts` and `frame-example` in
`out/abstract/{seed,self,quiet}/src/Lib.antt`. Both kernels recheck
the original and both self-specialized analyzers. A negative test
reverses the payload comparison in the emitted MIR and requires
`frame-links` to fail. [Native tests](mvp/frame_tests.py) separately
compare all 65,536 words and the return value in 876 executions.

Each [Checked](src/FrameOps.antt) result provides a successful Rattle
machine path, an invariant for all reachable single-thread states and
uniqueness of the return value and final memory for every finite replay.
The successful paths need at most one caller for clear and clone, two
for merge including the call to clone. The machine may refuse a stack
reservation and abort with stack overflow. These theorems use the
canonical initialized memory block and the linked Words calling convention.

[The loop proof](src/MIRRetry.antt) uses these contracts to accept
a stable trial or rewind a changed one. It also composes the subtree
scanner, emitter and clear routine to restore a body on exhaustion.
The [full build](STACK.md) checks those links in the self-optimized
table. The [recursive execution proof](EXECUTION.md) also checks trial
setup and the walk for each certified run. [Abstract transfer](OPTIMIZER_TOTAL.md)
proves that the dense frame implements all 16 opcode updates and control
predicates. [The recursive branch proof](BRANCHES.md) combines three
clones to protect a sibling result while the second arm runs. The
complete walk is proved for straight-line bodies and eligible dynamic
tests. [The control proofs](CONTROL.md) use the same frame contracts
for selected arms and repeated loop trials. [MixWalk](src/MixWalk.antt)
composes them through arbitrary nesting under the [frame and visit
bounds](MIXED.md). Native launch safety remains open.
