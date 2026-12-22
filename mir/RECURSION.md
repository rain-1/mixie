# Specializing recursive Rattle MIR

The pass rewrites the MIR function table and preserves the machine's possible
outcomes, event traces, deadlocks and fair termination behavior. Recursive
calls stay in the residual program. Specialization recurses on finite syntax,
so it never needs to predict how many times a function calls itself.

See [setup](README.md#reproduce) for the sibling Rattle checkout. With the
AnTT tools built, run these from the Mixie root.

```sh
make -C mir recursive   # inspect the generated MIR and execution observations
make -C mir verify      # both kernels, previous projections and new tests
```

## An example with a shared pointer

[Recursive.antt](src/Recursive.antt) constructs a three-function MIR program
that checks a chain of unary rules. An empty chain succeeds. A mode bit says
whether the rule is allowed. A stack byte holds the remaining depth.

1. The entry function allocates and initializes the byte. It passes a pointer
   and the mode to the visitor.
2. The visitor reads the byte. If there is a rule to check and the mode permits
   it, a helper decrements the same byte through the pointer. The visitor
   calls itself and restores the saved value on return.
3. The versioned visitor tests the mode once on entry. The enabled arm
   contains both calls and the restoring store. The disabled arm contains
   no calls. It still loads the byte, so an invalid pointer still faults.
   The theorem `exact` checks the resulting MIR syntax.

For an allowed chain of depth two, the writes in both runs are 2, 1, 0,
1, 2. They end by freeing the byte and returning true. Disallowing the rule
returns false for depth two and true for depth zero.

[Walk.antt](src/Walk.antt) is a test driver using Rattle's `enter`, tree
continuations and `World.perform`. It selects one thread, one stack address,
successful reservations and a 100-step budget. The driver reports internal
calls and memory accesses in addition to results. These observations are
separate from Rattle's external event trace. Neither the driver nor its
budget enters the machine proof.

## Specialization interfaces

| Entry | What it produces | Required evidence |
| --- | --- | --- |
| [`Program.specialize p`](src/Program.antt) | A new `Program` with local propagation and branch pruning throughout the function table | None |
| [`Versions.versions policy p`](src/Versions.antt) | The same pass with an entry test and two specialized bodies for selected functions whose first parameter is Boolean | None. The test checks the actual mode at every call. |
| [`Program.version e f`](src/Program.antt) | A function specialized for known Boolean locals at entry | `at-entry` requires `Valid e` for the supplied argument locals |
| [`Tags.specialize n k f`](src/Tags.antt) | A function with a leading switch on local `n` resolved to the first arm matching bit pattern `k`, followed by local specialization | `at-tag` requires the argument's integer bits to equal `k` |

All interfaces preserve the parameter and result types. The last two are
conditional specializations. Replacing a shared callee by one such version
requires evidence about every invocation, including recursive calls. The
first two interfaces supply unconditional program transformations. The
versioning policy is opt-in because it can duplicate code and add a test
even when the caller already knows the mode. No speedup is assumed.

[Effects.antt](src/Effects.antt) tracks Boolean facts about local values.
A successful copy propagates a fact. Assigning a Boolean literal introduces
one. Other assignments and calls invalidate their destination. Stores can
alias any memory. They preserve facts about locals because MIR locals have
no addresses. No load is assumed to repeat its previous result.

[Drive.antt](src/Drive.antt) returns a residual body paired with a proof
of equal `run_body` trees under the current assumptions. It visits both
conditional paths, integer switch arms, blocks, loops and storage scopes.
It forgets incoming facts at loop heads and storage scope entry and discards
facts at control-flow joins. Unsupported statements stay in place and
clear assumptions for the continuation. [Safety.antt](src/Safety.antt)
checks the exact output around overwrites, memory, call results, switch
priority and loop back edges.

## Why this covers unbounded recursion

The key boundary is [`Program.entry`](src/Program.antt) or
[`Versions.safe`](src/Versions.antt). Each proves equality of the trees
obtained by entering **any invocation**, with all value and generic arguments.
They keep declarations, statics, platform calls and foreign implementations
fixed. Calls inside those trees remain visible operations.

[Simulation.antt](src/Simulation.antt) uses that equality at the machine's
call transition. A caller, its continuation stack and the entire world
are the same on both sides. The other steps reuse the same choices, memory
requests, scheduling decisions and answers. The proof transfers single
steps, finite executions and infinite runs. It also checks the mover and
missed writes that Rattle uses to define fairness. Reversing the entry
equality gives the converse direction.

This covers arbitrary call depth, mutual recursion, indirect calls and
foreign callbacks. It preserves faults and possible resource exhaustion.
It does not prove a given program safe or terminating. The statement concerns
the upstream machine starting from invocations. It does not cover separately
resuming coroutine bodies by label or a backend that emits native code.

## Progress toward the proof checker

[Kernel.antt](src/Kernel.antt) is a manual MIR translation of
[`is_plain`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/kernels/proved/kernel/src/rewrite.rs#L38-L40)
from AnTT's proved kernel. The predicate classifies an eight-bit term tag.
Specializing at a tag leaves a Boolean return. The theorem `same` proves
the MIR equivalence. [test_recursive.py](test_recursive.py) compiles the
upstream predicate and tag definitions in a temporary Rust harness. It
compares that result against both MIR functions on every possible byte.

The Rust-to-MIR connection for this predicate is exhaustively tested.
The kernel proof starts from MIR. The recursive example is a separate
small checker. The [direct checker build](DIRECT.md) now specializes the
actual evaluator in Rust MIR and links it into AnTT's proof checker.

The [arena experiments](ARENA.md) now cover the kernel's record-label
loop and a recursive lambda fragment with mutable scopes. The tests use
the actual Rust term store and AnTT declarations. The proofs start from
the hand-written MIR representation.
