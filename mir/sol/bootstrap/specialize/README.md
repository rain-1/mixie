# Ordinary Rattle specialization

[The driver](driver.rt) links the [Rattle worklist](../bta/analysis.rt) and
[linked variant emitter](../emitter/emit.rt) into a single executable with
the production compiler. Run `python3 -B mir/sol/bootstrap/specialize/check.py`
from the repository root. This is an unproved diagnostic build. Only feed
it structurally validated B1 requests. The driver accepts up to 1,024
little-endian input words and stages up to 2,048 output words. Its test
protocol prints status and count followed by the emitted decimal words.
The harness checks the cursor, validates the requested bindings against
the echoed request and saves the observed sequences to
`out/specialize2/outputs.json`.

[The decoder](../residual/runner.py) accepts words or little-endian bytes.
It checks framing, reconstructs the original static environment at every
linked call and rejects inconsistent incoming environments. It invokes
[the independent validator](../validation/validator.py) before exposing
a decoded program. Use `execute` for raw inputs. `evaluate` expects an
already validated object. The caller must compare the embedded request
with the intended one when accepting externally supplied residuals.

## Why the comparison works

The validator computes register facts at source instruction entries.
At entry, inputs are unknown and all other registers are zero. On an
incoming edge, a previously unseen row receives that edge's facts.
Further incoming edges retain a constant only when all predecessors agree.
A row can be discovered once and each constant can become unknown once.
Every change schedules that row, so an empty worklist means each transfer
has contributed to all of its possible successors. A missing early branch
edge is reconsidered if a condition becomes unknown. A known overflowing
addition has no successful successor. Loads and call results are always
unknown in this check. Thus induction on finite executions establishes
that each reached constant equals the corresponding register. This
argument is independent of the emitter's scratch buffers and summaries.

Relate frames by equal program counters, registers, original static
arguments and return destinations. Relate the two arenas and staged
outputs by equality. Constant substitution reads a bound word. Each
changed branch jumps to the target selected by its proven condition.
Both rewrites consume one step and preserve the relation. Linked calls
use an environment checked at every incoming edge, including back edges.
Fallback calls run the original image with the same arguments. Ordinary
instructions and return transitions are unchanged. Consequently fuel
exhaustion, refusal and late failures occur with identical pending writes,
and only a successful outer return commits the prefix. This is a manual
simulation argument. The mechanized results cover [local facts](../facts)
and [one specialized client](../certificate).

The effectful client has a static dispatch followed by a runtime branch,
load, staged write and return. The tests sweep fuel, capacities, input
lengths, both modes and both runtime paths. Shared B1 examples additionally
exercise recursive calls, partial bindings, overflow, and rollback.
