# Modular verification experiment

Freeze this before collecting results. Build on 81bdb7a. Leave the reserved
RIV-146 evaluation untouched. Use the same reviewed input image, sites,
statements, native Nat support and two unmodified kernels as RIV-216.
Reject partial results and treat a failed kernel verdict as final.

## RIV-217 and RIV-212

Compare duplicate stock controls, the two generated modules in separate
scratch builds, and both modules with shared dependencies and the open
codec substitution proof in one graph. Reuse source identities across
fresh processes, never reuse a proof verdict. The private stock elaborator
cache is allowed to work in every arm. Run real instruction table clients.
Repeat the cold, warm and edit sequence with independent trees. Rotate
worker assignments. Track total process CPU including generation, lookup,
source linking, elaboration and validation, elapsed time, peak RSS and
kernel replay. Use the paired mean of stock duplicates per round and
report each round and the median change. The absolute fractional stock
gap indicates noise. Include the model with one invalidation, including
the cost of rechecking the replacement. Do not equate parallel elapsed
time with sequential build latency.

* The primary development trace is one cold check, one unchanged restart,
  a proof-only edit, a change to the offsets dependency and a change to
  the common dependency, all cumulative. Count full checks at each step.
  This tests both narrow and broad invalidation.
* Replay-only sensitivity at 1, 10 and 100 repeats keeps the previous
  horizons. Charge preparation before the first replay. A second cold
  setup at the midpoint of 100 is a conservative replacement model.
  The high horizon is an optimistic screen, not an observed edit rate.
* For a fresh client choose the policy before seeing its timing. Based on
  RIV-157 and RIV-216, compare both modules on the fast kernel and offsets
  alone on the proved kernel against stock. For the default dual-kernel
  edit loop keep stock unless the adoption criteria below pass. Explicitly
  distinguish a new codec client from a different family.
* Assess an original non-codec client separately. Hold promotion unless a
  substantial workload saves 10% net CPU over the development trace and a
  different family independently improves beyond stock noise. A negative
  result should identify which work to remove or target next.

## Boundaries

Support only reviewed module and site shapes. A source hit must match a
digest independent of the store. A source miss or corrupt entry requires
regeneration or stock fallback. A broken proof must fail. Report what
is measured, what is modeled, and where Python still makes decisions.
