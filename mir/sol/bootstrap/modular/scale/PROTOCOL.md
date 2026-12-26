# Scale test on kbld.uk

RIV-224 and RIV-217. Freeze the following choices before timing. Use the
RIV-223 checkout f6e893e, pinned AnTT tools, native Nat, one worker per
invocation, and no held-out inputs. A feasibility build established that
the union of these ten stock roots has 177 modules and 11,563 items.

* Use ABI, Certificate, Composition, Facts, TemplateLaw5, InstrTable,
  MirSem, Heap, CoreCalls and SegCert in that order. Check their public
  proof obligations by name, including the original six instruction
  table claims. Require both unmodified kernels, no axiom dependencies
  on the named claims, identical public statements and all expected
  object identities. An error aborts the run. Never trust a cached verdict.
* Four rounds, each with four parallel private arms. Assign separate,
  joint stock A, generated, joint stock AA to CPUs 0,1,2,4. Rotate by
  one per round. Each event starts a new Python process. Use a fresh
  directory per round and arm. Report total CPU including setup, validation,
  generation, elaboration and kernel checks. Report elapsed time under
  this schedule and the maximum GNU time process peak, not combined memory.
* For **cold scaling**, compare separate stock (ten fresh caches, one
  audit per root) with the mean of two joint stock builds (one private
  cache, one audit for all ten). No reuse across arms. Derive and check
  the expected union independently. Count shared modules only once.
* For **marginal specialization**, compare the actual generated Take
  and Offsets pair plus four module laws and two open codec substitution
  proofs against those same joint controls. Use the original five-event
  RIV-217 sequence from ../PROTOCOL.md, including the two dependency edits.
  Reuse only source entries and private elaboration state within an arm.
  No other variants or horizons will be chosen after seeing results.
* Compute medians of within-round ratios. Use the absolute gap between
  joint controls divided by their mean as an indication of variation.
  Preserve all raw rows. Require at least 10% net CPU saved over this
  development sequence and a repeatable gain outside the codec family
  before adopting specialization. Measure the independent family under
  its own precommitted plan. Stock batching gains cannot satisfy this gate.
