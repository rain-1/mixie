# Producer evaluator specialization

RIV-227 tests the original ten Producer7 judgments in a joint source check
with the existing FrogSpec project. FrogSpec proves the minimum route
energy recurrence. Both projects are non-codec. The committed diagnostic
counts in modular/lookup/reads.json show 19 private eval reads and 27
execute reads in the reviewed Producer7 replay, compared with seven
successors reads. This motivates testing the evaluator boundary. Counts
do not estimate time or predict a speedup.

Replace the environment-bound eval alias with the opcode dispatcher
residualized from the corresponding execute clauses. The environment
arguments are captured at their current lexical scope, while opcode,
continuation and machine state stay open. Check an explicit equality to
the original execute at every opcode for arbitrary inputs and state.
Keep the original public declarations and proof terms. Compare the
kernel-printed statements for all ten Producer7 judgments and the nine
existing FrogSpec theorems. Require both stock kernels to accept the
complete graph and every named claim with zero axioms.

Use CPU 3 on kbld.uk, one worker, three rounds. Rotate stock A, stock B
and residual one place left per round. Each arm uses a fresh process and
private joint cache, including both source checks and one both-kernel
audit. Include source assembly, residual generation, open law checking,
and signature extraction in wall and process-tree CPU costs. Record
wall, CPU, peak RSS and stock-versus-stock variation. Summarize the
median paired savings relative to the stock mean. A positive repeatable
result must improve wall and CPU in every round and exceed duplicate
stock gaps. Never swap candidates after timing or inspect holdout9.
