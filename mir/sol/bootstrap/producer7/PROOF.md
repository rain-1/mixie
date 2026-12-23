# From a successful machine execution to the specialization law

## Statement and operational assumptions

Let S be the unbound reviewed graph with SHA-256
`b123d384fbe714d82b7e675e69585b4f89b07356185c8312b596b3a115d6b560`.
Its entry is `projection::project`. Execution here means the instruction
semantics of [Machine.call](../lowering/machine.py) after graph installation
by [Graph](../selfapply/graph.py). Program counters in this document are
zero-based instruction indices within the indicated function.

Assume a structurally valid B1 interpreter I as in
[Program](../semantics/reference.py), at most 1,024 words, with s ≤ 32
word parameters, a vector P of exactly s unsigned 64-bit words, and no
program parameters. A call would require a program parameter, so opcode 8
cannot occur. The code has c positive instructions, d inputs and r
registers with d ≤ r ≤ 65,536. All slots, operands and successors are in
range. The image ends at the end of instruction c−1. Cycles are allowed.

Assume immutable inputs and separate output and work slices, valid
64-bit addresses and the pinned core contracts for length, slice indexing,
splitting and unsigned overflowing addition. The result concerns completed
executions returning status zero. They must have enough machine steps,
space and producer fuel for all executed operations. In particular with
image length b, stride h = 1+2r, request length L = 5+b+3s and output
capacity C, compile needs at least L+C+1+4s+ch+2c work words. Direct
dispatch reserves another 1,125 words. The graph path checks
3n+10+2m+operand_length+101 work words for n graph words and m control
slots. Its output needs 3+n+bound_length words. The producer starts
with one million fuel units. The dynamic execution budget f is independent
and can be zero. No claim asserts that these resources suffice for every
input or that every call succeeds.

We prove the following for successful applications, using application
of a closure in the sense of [backend.apply](../futamura/backend.py).

1. S(I,P) returns a single-variant packet encoding I, P and a target T
   with the same checked observations as I for every dynamic invocation.
2. S(S,I) applied to P returns the same packet.
3. S(S,S) applied to I returns the same compiler as S(S,I).

The graph subject in the last two equations is S. An arbitrary graph
whose helpers can re-enter a modified entry with another tag is outside
these equations.

## Relating the checks to the machine

The [checker](check.py) starts each segment at a loop head or an
instruction boundary with arbitrary live values satisfying its domain.
The path interpreter reads the installed instruction objects. Copy,
constant, product projection and construction are register operations.
A slice is a pointer into an allocation plus a length. A store at j changes
exactly that array cell. Stack locals have distinct allocation names.
Strict unsigned operations agree with integer arithmetic wherever the
machine returns normally. The signed pending counter also has exact
arithmetic on such paths. The only modeled wrapping operation computes
the low 64 bits and a separate carry. A branch splits on the value 1.
Induction on the instructions until the next cut gives the symbolic
register expressions, local stores and ordered calls. Impossible branch
conditions are discarded only on UNSAT. Unknown solver results fail.
Uninitialized symbolic reads, unexpected instructions and uncut loops fail.

Callee events describe arguments, success results and order. The executor
does not inline their effects. The following frame rules justify composing
the events. All are for this pinned code.

* Copy, prepare, initialize and append write only the stated destination
  and, where present, cursor and fuel. Charge changes only fuel. The
  caller either propagates failure or tests the returned status before
  continuing. The exception is the infallible unit-returning copy.
* The two merge calls use separate cuts. Each writes only the target row.
  Scratch is untouched. The queue segment after a call reads its Boolean
  and scratch. The second merge uses the post-state of the first.
* The emitter's initialization, analysis and append events use disjoint
  memo, facts, scratch and staging slices. The analysis call can change
  facts and scratch. No instruction reads their new contents until the
  next cut. Successive appends compose at the updated cursor. The cursor
  is read for the record before the placeholder and again after the body.
  In particular the local zero at entry describes the cursor **before**
  the two initial append events.
* In bind, packet header stores and the copied graph suffix are disjoint.
  The optimizer reads that completed packet. Its output and the prepared
  data are disjoint. Both copies to the closure follow the header and
  occupy disjoint intervals. In compile, split_at_mut partitions the work
  allocation in order. Renaming each interval as a separate array preserves
  every read and write because the pointers stay inside their intervals.
* Failure exits on the paths above return nonzero immediately. They cannot
  lead to a successful artifact. Thus the call summaries may restrict
  effectful calls to successful returns. The cutpoint arguments below
  compose local stores with those events in execution order.

The manual frame and loop arguments are essential. A local solver check
alone does not establish a theorem about a completed execution.

## Request and entry rows

In `template::prepare` the loop at 48 checks the s signature words.
The loops at 85, 102 and 125 write the five-word header, image and s
triples. For each loop the invariant is that the prefix strictly before
the index has its specified value, and the next store writes just the
next element or triple. The initial prefix is empty. The back edge
increments the index by one and the exit is at the corresponding length.
Thus the returned prefix has length L. In `template::compile` the loop
at 194 copies that prefix and 217 updates only offsets 7+b+3i. Hence
the exact request is

```text
R = [1,1000000,1,b,s] ++ I ++ concat([i,1,P[i]] for 0 ≤ i < s).
```

The `template`, `initialization` and `connection` checks track these
indices and the slices passed to the next function. In `initialize`,
memo[0] becomes 5. Loop 37 clears both columns and loop 59 advances
by three because each binding has length one. The signature word at
10+i is zero, so the two columns at 1+i and 1+s+i become 1 and P[i].
The emitter's variant loop at 141 starts at zero with one variant.
Only opcode 8 can add another. The root image starts at 5 and has b
words. Loop 179 copies the two memo columns to bindings. The wrapper
passes those columns and an empty call table to `analyze`.

Let B(j)=jh. Row j stores a live bit at B(j), then pairs of tag and
value at B(j)+1+2k and B(j)+2+2k. A dead row denotes the empty set.
A live row admits register function u when every tag-one cell equals
u(k). A zero tag imposes no condition. Outside [0,c) take every row
dead and every queue bit false. This defines the predicate `rows` and
the Boolean `flags` in [Simulation.antt](Simulation.antt).

In `analyze`, the offset starts at 5+s. Loop 70 saves it at scratch[j],
zeros scratch[c+j] and advances by the encoded instruction length.
Loop 107 clears exactly the h cells of row j. Induction gives every
instruction offset and all-zero rows, independently of prior scratch.
The entry writes mark row zero live. Loop 133 sets tags from d to r−1,
so those registers must be zero and inputs are unrestricted. Only flag
zero is set and pending is one. Thus every initial register function is
admitted. Every clean row is dead, so the initial stability condition
holds vacuously. These are the `worklist` and `connection` segments.

## Analysis trace and closure

The worklist invariant at 156 has four parts.

1. All tags and flags are bits. The offset table is unchanged and
   pending equals the number of set flags.
2. Rows only grow as sets of admitted register functions. In particular
   every initial register function remains admitted at PC zero.
3. For each clean row and every function it admits, each successful
   concrete successor is admitted by its destination row. For a load
   require this for every possible result. For a failing sum there is
   no successor. This is precisely `Stable` after resolving the source
   instruction's static read or conditional.
4. The scan PC stays in [0,c). Only the popped PC can have its flag
   cleared in an iteration.

For the merge lemma use the `join` segments in `analysis::merge`.
The header stores a live bit and initializes changed to freshness. At
loop 21, registers strictly before index i have been joined and the
rest are untouched. For each register the incoming pair is the source
pair except at the destination, which substitutes the computed pair.
A fresh row takes that pair. An existing dynamic cell stays dynamic.
An existing known cell becomes dynamic if the incoming tag is zero
or the values disagree, and otherwise retains its value. This covers
both the old and incoming sets, preserves bit tags, and sets changed
on every loss of precision. The pair stores affect only the current
register. Distinct rows are disjoint by stride. On a self-edge both
reads precede both writes and earlier cells cannot affect this cell.
The live bit does not overlap a pair. This proves the prefix invariant
at i+1. At i=r, changed is the OR of freshness and every loss, including
when r=0. In particular a false return implies the original row was
live and unchanged.

If a scanned flag is clear the scan changes neither queue nor facts.
Otherwise the code clears the flag and decrements pending. The
`transfer` segments from 156 to 484 give the following for an arbitrary
admitted u. Each operation that writes a register uses the pre-state
values, including when a destination aliases an operand.

| Opcode | Coverage of successful execution |
| --- | --- |
| 0, 1 | Literal or binding P[slot] is written at the specified destination. |
| 2 | For two known inputs, a carry removes the edge. A successful sum fits and equals the low word. With any dynamic operand the result is unconstrained. |
| 3 | Known inputs give the equality bit. Otherwise the result is dynamic. |
| 4 | The destination is dynamic, covering every possible loaded word. |
| 5 | The unmodified row reaches the next PC. A failed write needs no edge. |
| 6 | The row reaches the encoded jump destination. |
| 7 | A known zero selects the second arm and a known nonzero the first. Otherwise both are merged. |
| 9, 10 | Both destinations are the sentinel c. There is no ordinary successor. |

The only two-edge instruction has no destination register. If its first
edge is a self-edge it joins the current row with itself, leaving the
source of the second merge unchanged. If both edges have the same
destination the second join still covers both. In every case the
`propagate` premise follows by applying the merge lemma to the indicated
successors and retaining other registers. The transfer proof only needs
the concrete operand when its tag is known. Such values are words by
construction. Dynamic values need no additional restriction.

At 484 and 515 the sentinel bypasses merge. For each real destination
whose row changed, the code sets the flag and increments pending exactly
when the flag was previously zero. A second edge sees the updated flags.
The two scratch regions are disjoint. The pending-count invariant follows
by adding the change to this single bit at each update. Its range is
0 through c, within the signed counter domain. The scan advances modulo c.

For the AnTT trace take a snapshot at each visit to 156, with `popped`
true exactly at the processed PC, or nowhere on a skipped iteration.
Extend a completed trace by repeating its final state with no pops.
The merge lemma gives `grows`. Every changed row is dirty on return
to 156, giving `unchanged` for every clean post-state row. Only a pop
can clear a flag, giving `cleared`. The table gives `propagate`.
The `preserve` proof uses this transfer for the popped row and
`lift-row` for other clean rows. Induction in `trace-stable` and
`trace-entry` establishes stability and entry inclusion at every visit.
Success exits via 555 with pending zero. The count invariant makes
every flag false. This proves the required closed relation even with
cycles. No fairness or termination assumption on the B1 program was used.

## Emission and observations

The `connection`, `decisions`, `emission` and `publication` checks
follow the actual append events. At append loop 19, after i iterations
the cursor advanced by i and the i new cells are the corresponding
prefix of the argument. Each iteration copies one word and advances
both indices. It returns zero at the length. The earlier capacity and
charge checks can only refuse. No source aliases the destination.

The initial events append [2,L,0], R, a record placeholder and the
first 5+s words of I. At emitter loop 305 the source offset is the
start of PC j and the staged suffix encodes exactly j instructions.
Each path consumes exactly the encoded length, increments j once and
appends one complete instruction. A live static read becomes
[0,2,destination,P[slot]]. A live branch with a known condition becomes
[6,1,taken]. Otherwise the original words are copied. The indicated
condition equals u(selector) whenever the row admits u. Hence at every
admitted state the resolved target and resolved source agree. A dead
row has no obligation. All jump indices still refer to the same PCs
because every replacement has one instruction. This establishes
the `rewrite` premise without checking any emitted result for equality.

At exit the length patch uses cursor−record−1. The variant count is
patched to one. The final charge precedes loop 630, whose prefix
invariant is output[0:i] = staged[0:i] with the rest of output unchanged.
Thus the returned prefix is exactly

```text
[2,L,1] ++ R ++ [length(T)] ++ T.
```

Now apply `successful-specialization` at the last snapshot. The preceding
arguments supply each hypothesis. The kernel proof normalizes one
instruction, applies successor coverage and inducts on dynamic fuel.
Equal PCs spend one step even for a folded branch. Bounds, capacity,
overflow, refusal and timeout use the same failure observations. A
return commits the same staged writes. Invalid entry arguments take
the same failure path. This proves the first equation for status,
return word, output count and the entire arena.

## Graph specialization and the other projections

Use `projection`, `optimize` and `reachability`. For a graph subject,
bind constructs [3,tag,1000000] followed by the unbound graph. The tag
is 2 for a prepared interpreter and 4 for a copied graph. Copy loop 1
has the same prefix invariant as publication. The optimizer receives
policy 1. Its loop 175 copies the entire graph, then writes the bound
bit and tag. Only the m control records are subsequently edited. The
entry identity and linked payload are unchanged.

Loop 210 zeros marks. After j iterations at 224, marks are exactly the
union of explicit jump targets from the first j records. A comparison
at 281 folds only when its input is register zero and the policy permits
the comparison. Its literal is the comparison of the fixed tag with the
encoded word. The next branch can become an unconditional jump only
if it uses this destination and has no explicit incoming edge. It is
not the entry. Every path to it must therefore fall through the
comparison. The two instructions still cost two steps. The new jump
uses an original branch destination, so no rewrite introduces an edge
into another previously unmarked branch. Later loop iterations can
see the installed jump but cannot fold it as a comparison.

Loop 440 clears the marks again. Initially just PC zero is marked and
stacked. Each pop at 468 pushes every unmarked successor and marks it
immediately. A conditional uses the updated set for its second arm.
Every marked PC is reachable, and every marked PC no longer pending
has all its successors marked. At empty stack these facts give exactly
the reachable set by induction on path length. Loop 595 replaces only
unreachable records by traps. Publication at 649 preserves the whole
remaining graph. On the reviewed S, register zero is immutable and
unchanged helpers cannot re-enter this entry, as checked by
[graphlaw5](../graphlaw5/README.md). Thus instruction induction gives
the same dispatch, arguments, heap effects and budget on the bound tag.
The two relevant installed entries also have separate kernel execution
proofs. Their bodies depend on S and the tag alone.

Bind emits [5,n,used], the n optimized graph words and the exact operand
prefix. For I that prefix is the prepared template proved above. Calling
the installed tag-2 entry therefore calls compile with exactly that
template and P. Direct tag-1 dispatch prepares the same template in its
first 1,125 work cells. The prefix invariants show that the result does
not depend on old work contents or excess capacity. This gives equation
two. For S as operand the prefix is S itself. Calling the tag-4 entry
on I therefore repeats bind(S,I). The same tag, graph and prepared
data produce the same compiler, giving equation three.

## What connects the build to this result

[correspondence.py](correspondence.py) checks the source hashes, compiler
and native driver, reconstructs the linked entry from the freshly lowered
modules and compares every byte with S. It exercises loops, a weakening
back edge, a diamond, zero registers, all 32 bindings, overflow after
staging a write, loads and short budgets. It compares all three produced
artifacts and full dynamic observations. This evidence detects build and
execution disagreements on the corpus. It cannot prove the frontend or
native backend correct on all inputs. Transporting the result to the
source or native executable requires the corresponding semantics-preserving
compiler assumption. No native success is used to infer a machine lemma.
