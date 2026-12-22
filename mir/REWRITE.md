# Expression rewriting and profitability in Mixie

The [search](SEARCH.md) finds a state the loop can reuse. Mixie now
uses the facts at that state to rewrite every expression in the loop
and decide whether the rewrite removes any conditionals. It uses the
same rewriter for each startup step, with that step's own facts.

Run from the repository root with the [Rattle toolchain](README.md#reproduce).

```sh
make -C mir rewrite-test
make -C mir verify
make dp-test
```

[The packed test](mvp/rewrite.py) generates a certificate in
`out/rewrite/src/Lib.antt` and summarizes the checked statements in
`out/rewrite/report.txt`. A successful run checks four examples with
both AnTT kernels. Python supplies the test plans, budgets and theorem
statements. It supplies no predicted addresses, traces or memory images.

## A rewrite inside arithmetic

In the [nested example](src/RewriteChecks.antt), slot 0 is always
true. Slot 1 and the input item have unknown values. In pseudocode,
the second update starts out as

```text
(if item then (if slot[0] then 7 else 8) else slot[1])
  + (if (if slot[0] then false else true) then 9 else item)
```

Mixie returns

```text
(if item then 7 else slot[1]) + item
```

The left operand keeps its outer conditional. On the right, rewriting
the guard produces false, so Mixie chooses the second arm. Four
conditional sites become one. The other update, `slot[0]`, becomes
`true`. This substitution by itself saves zero conditional sites.

| Packed case | Search result | Rewritten loop | Decision |
| --- | --- | --- | --- |
| Copy a known slot | Stable at 0 | Slot becomes a literal, zero savings | Keep the original |
| Nested arithmetic | Stable at 0 | Four conditional sites become one | Install immediately |
| Three strides | Stable at 2 | Two conditional sites become zero | Install after two startup steps |
| Swap opposite flags | Exhausted at budget 3 | Ignore the speculative rewrite | Keep the original |

The [three-strides](dp/examples/three-strides.rec) loop recovered from
the final block has five simultaneous updates. All reads refer to the
old slots.

```text
[(slot[0] + slot[3]) + slot[4], false, false, slot[0], slot[3]]
```

## How the program works

[RewriteCode.language](src/RewriteCode.antt) is one Mixie tree program.
Its static input is the vector of facts, and the update syntax is dynamic.
This reverses the roles of the inputs in [transfer](TRANSFER.md). The
same compiled rewriter can process different updates with the same facts.

```text
compiler = Stage.run Stage.boot RewriteCode.language
program  = Stage.run compiler (vector facts)
result   = Stage.run program (rows updates)
```

[RewriteData](src/RewriteData.antt) exposes both operands of every
binary operator to the fold. Labels 0, 1 and 2 encode a slot, an index
step and a conditional. Higher labels encode binary operators. Opaque
literal and reference payloads retain the transfer encoding. Round-trip
proofs cover all seven binary operators and every expression constructor.

The dynamic fold returns a pair of rewritten syntax and one savings bit.
Index subtrees carry suffixes of the fact vector for slot lookup. An
absent or unknown slot keeps its original index. A known slot becomes a
literal Boolean. A conditional whose rewritten guard is a Boolean uses
that key to select an arm and sets the bit. Otherwise the fold rebuilds
the parent with the rewritten children and combines their bits with OR.
The same rule combines the update list. Arithmetic values stay opaque.

## Mathematical guarantees

Let N count conditional sites in the syntax and let R be the reference
simplification at a fixed fact vector. [RewriteCost](src/RewriteCost.antt)
proves N(R(e)) ≤ N(e) by induction. Consequently a strict decrease in a sum
is equivalent to a strict decrease in at least one summand. Removing a
known conditional saves at least its root site. This proves that a single
bit suffices even for arbitrarily large counts.

[Rewrite.expression, rows and correct](src/Rewrite.antt) establish the
following equality for **all** plans and fact vectors, including mismatched
lengths.

```text
Rewrite.apply p f ≡ ((Phases.rewrite p f).updates, Phases.improves p f)
```

The proof compares entire syntax trees. The reference semantics theorem
`Phases.sound` then preserves evaluation for each concrete state satisfying
the facts. [TransferOptimize](src/TransferOptimize.antt) uses the Mixie
results for the profitability gate and all scheduled updates. For every
budget it proves equality with the reference schedule and emitted MIR,
answer preservation and the existing upper bound on dynamic condition
evaluations. The optimization criterion counts static conditional sites.
It gives no wall-clock speed guarantee.

The DP frontends use the direct residual construction.
[RewriteCode.identical and self](src/RewriteCode.antt) prove that both
the bootstrapped compiler and the self-specialized shape analyzer emit
exactly that program. Static branch tests disappear. Dynamic selects
still inspect the input syntax and facts.

## Packed memory to a checked schedule

[RewriteRun](src/RewriteRun.antt) and [RewriteProof](src/RewriteProof.antt)
connect six invocations of the linked Rattle MIR evaluator on one
evolving block per case.

1. Bootstrap the generator by applying Mixie to itself.
2. Reset the mode with one checked store and generate the rewrite compiler.
3. Run the existing generated search program with its dynamic budget.
4. Project the vector from the search result.
5. Apply the generated compiler to that vector to get a rewriter.
6. Run the rewriter on the update list.

The [shared execution proof](src/StageChain.antt) preserves old handles
across allocations. On exhaustion, projection returns the empty vector.
The fixed six-call demonstration still runs the rewriter and discards
its output when installing the schedule. The regular optimizer skips
this speculative work.

[TreeRead.load](src/TreeRead.antt) reconstructs complete represented trees
using Rattle byte loads, the existing descriptor decoder and the original
operand table. [RewriteRead](src/RewriteRead.antt) proves that the input
update tree's size plus two bounds the required read depth. For every
accepted denotation replay with represented code and input, the decoded
updates and bit agree with the reference. The decoder's correctness
assumes representation. It is not a validator for arbitrary untrusted
syntax.

[RewriteSchedule](src/RewriteSchedule.antt) uses both handles in the
**final** block. It distinguishes a read failure from a valid fallback,
installs the decoded loop body on a profitable hit and supplies the
startup prefix. The resulting schedule has the reference answers,
condition-count bound and emitted MIR. Negative tests corrupt a literal,
savings decisions, the result handle and the installed loop body.

## What remains

The machine certificates use fuel 1024 and call depth 96, giving at most
97 caller entries per invocation. They include an accepted arena cursor
and a separate abort path for a denied first frame. These witnesses cover
the four concrete chains. The general theorems assume successful returns.

The proof driver still initiates each call, prepares the search program
and packs the initial block. The [unified path](UNIFIED.md) now makes the
installation decision in Mixie at tree level. This packed example
still makes that decision and builds the schedule in AnTT. The general resource bounds, initial placement,
a continuous MIR driver and verified native lowering remain open. The
55-program benchmark exercises the tree optimizer. Only the four examples
above run this full packed chain. See the [roadmap](ROADMAP.md).
