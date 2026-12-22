# A lockstep proof for AnTT's evaluator

[KernelGraph.checker](src/KernelGraph.antt) proves that the graph
extracted from the specialized proved kernel has the same observations
as the original at **every step**. Start at any generic entry with any
mode, heap and locals. Give both runs the same sequence of choices.
They emit the same events at each transition and have equal heaps,
locals, logical call stacks, program counters and completion or failure
status. The observation erases only the physical version of a function.

This is a theorem for every step index, including all finite prefixes of
a nonterminating computation. There is no bound on recursion depth.
It is conditional on the [shared semantics](#what-remains-trusted)
of the unchanged Rust code.

## From rustc to the theorem

The [direct build](DIRECT.md) gives rustc two fresh private function
identities for each of 37 evaluator functions. Seven more functions call
the evaluator with a literal mode. The comparison covers all 44 input
bodies, all 44 generic output bodies and all 74 new bodies. No block is
removed, including blocks made unreachable by a folded branch.

| Source terminator | Blocks | Representation |
| --- | ---: | --- |
| Test on the mode | 12 | False and true successors |
| Other switch | 113 | Ordered value and target pairs plus default |
| Direct call inside the table | 73 | Logical callee, mode operand, version, return and optional cleanup PCs |
| Jump | 156 | Target PC |
| Return or resume unwinding | 50 | Normal or exceptional exit |
| Other | 267 | Unchanged code including external calls, drops and assertions |
| **Total** | **671** | |

[The extractor](direct/graph.py) reads the stock and emitted listings
separately. It interns each block's unchanged parts using a shared
dictionary and exact equality. The key includes the logical function,
declarations, block header, statements, and remaining terminator data
such as call operands and destination. Changed code gets a different
key even if the change occurs in an unreachable block. The numbers
encode equality within this pair of listings. They do not authenticate
the source across builds.

[The typed audit](direct/audit.rs) independently encodes control
fields directly from rustc's typed MIR. The build compares these fields
to the text extraction for all 162 bodies. The audit checks statement
kinds, block counts and cleanup flags. A changed terminator must be a
mode test becoming a jump or a call differing only in its function
operand. For versions cloned from a generic body, the audit checks the
original to generic and generic to version steps. The separate
[listing comparison](direct/validate.py) also checks the surrounding
code, excluding allocation hexdumps.

The generated [certificate](src/KernelGraph.antt) ends with three
checks. AnTT computes the first two by definitional equality.

1. `baseline` establishes that the unspecialized machine reads the
   extracted input unchanged.
2. `exact` establishes that [Graph.compile](src/Graph.antt) computes
   the complete emitted tables. The seven unversioned callers reuse
   their single generic body in all three tables.
3. `checker` applies [Lockstep.sound](src/Lockstep.antt) to that equality.

## Why recursion and mutation preserve the mode

[Control](src/Control.antt) separates the actual immutable Boolean
from mutable locals and memory. A generic frame permits either Boolean.
A specialized frame must carry the actual Boolean as its version tag.
The invariant applies to the running frame **and every suspended caller**.

A literal establishes a fresh fact. A forwarded operand inherits its
caller's fact. A dynamic operand enters the generic body. On a call,
the machine saves the caller's locals, mode and both continuations.
The heap stays shared. On return the handler receives the child's
locals and current heap, so a child's writes remain visible. An
exception takes the saved cleanup edge or keeps popping if there is
no handler. Each resumed frame recovers its own fact. Mutual recursion
requires no expansion of a callee body.

The one-step theorem proves that these relations survive each possible
transition. Induction on the step index then yields equality of all
observations. The handler may change the heap and locals, perform
external operations, re-enter a generic function, raise an exception
or fail. It receives the logical program point and actual Boolean,
without access to the version tag.

[GraphMemory.kernel-memory](src/GraphMemory.antt) instantiates the
proof with Rattle's `perform_memory x86_64`. Each shared handler can
issue a sequence of memory operations whose later requests depend on
earlier answers. Events retain the requests, choices and answers.
Undefined and impossible operations have distinct failure results.

[GraphTests](src/GraphTests.antt) exercises a recursive example in
which the leaf stores 42 and three suspended callers load it, yielding
168. It also checks cleanup after multiple unwinds and a failed write
to read-only memory. A separate scripted handler follows paths from
the extracted `opened` and `whnf` entries through `force` and an exception
in `chase`. It checks that cleanup observes the earlier mode-dependent
write. Those memory actions are test inputs. The native integration
test runs the real evaluator on proof objects.

## Reproduce

Follow the [toolchain setup](DIRECT.md#reproduce) and run from the
Mixie root.

```sh
make -C mir verify
make -C mir direct-probe
```

The first command checks the saved proof and the wider MIR suite.
The second rebuilds both binaries, requires a fresh certificate matching
the saved one and runs the native tests with GDB. Use `make -C mir direct`
to omit the debugger. See `out/direct/` for the two MIR listings,
`order`, `typed/`, regenerated certificates and checker logs.
After a build, `(cd mir && python3 -B -m direct.graph)` regenerates
`out/direct/KernelGraph.antt` for inspection without editing the saved proof.

[The mutation tests](test_direct.py) separately feed altered listings
to AnTT, bypassing the typed comparison to exercise `exact` directly.
A changed store, return edge, cleanup edge, recursive version or jump
must each produce a type mismatch at `exact`. The two continuation
mutations must also fail the typed comparison. No altered checker runs.

## What remains trusted

* The Rust driver and Python adapter connect rustc's optimized MIR to
  the [typed control representation](TYPED.md). AnTT now proves the
  translation from this representation to both graphs. Exporting the
  compiler data and identifying shared effects remain trusted.
* The mode must stay immutable and unaliased. The driver checks the
  Boolean type and restricts executable uses to copies and moves.
  The proof assumes that these reads are valid and that eliminating
  a mode test has no other observable effect.
* Equal keys must denote the same operations in both versions, including
  pointer and alias behavior, calls outside the table, drops and unwinding.
  The theorem quantifies over shared handlers. A refinement proof from
  Rust's execution semantics to such a handler remains open. Code that
  observes physical function addresses or native stack layout can break
  this assumption.
* The pinned compiler, linking, runtime, proof kernels and enabled native
  extensions remain in the trust boundary. The argument establishes
  neither native resource bounds nor the correctness of the checker's
  typing rules. It concerns preservation by this particular transformation.
