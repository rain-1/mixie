# RIV-49 · What does one change cost?

**First investment:** give authors a fast local check of the actual ten
inputs and the installation proofs. Keep a clean, independent replay for
release evidence. The checker already reuses unchanged modules effectively.
A faster solver or a new IR would miss the biggest immediate opportunity.

## Reproduce the baseline

With the [pinned tools](README.md#reproduce), GCC, Python 3.10+ and Chez
Scheme, run from the repository root.

```sh
make -C mir audit
```

[The runner](mvp/audit.py) uses a temporary copy of the proof project,
absolute mounts pointing to the existing Rattle checkout, private caches
and a temporary export directory. It leaves the working proofs and the
normal ten-program outputs alone. Read `out/audit/{edits,pipeline}.json`
and the individual edit logs. For a partial run, use
`python3 -B mvp/audit.py --only edits` from mir with AnTT on PATH.
The other choices are `pipeline` and `development`.

### RIV-54 · Fast development checks

Run `make -C mir ten-check` while editing. It checks all ten MIR inputs,
the shared admission and installation terms and the altered Paths example.
It trusts unchanged entries in `out/ten-check/cache` and writes only to
the development directory. It does not publish an executable or check
the printed tables. Use `make -C mir ten-dp` for those artifacts, two
independent kernels, input and output mutation tests and native runs.
That command continues to use fresh temporary caches.

The development phase of the audit runs the real command in a disposable
copy. One run took 5.291 s cold, 0.166 s unchanged and 0.248 s for the
same two-example edit. It rejected a wrong Nonadjacent answer (13 instead
of 12) and a changed digit limit (27 instead of 26) using the primed
cache. Reverting the edits passed. Timings are in
`out/audit/development.json`.

### RIV-51 · Shared proofs for arithmetic temporaries

[TenScore](src/TenScore.antt) now uses [DPScalar](src/DPScalar.antt)
for 13 additions, four multiplications and two subtractions across all
eight array scores. The two grid problems use a different execution proof.
For example, the Nonadjacent addition used to require

```antt
R.calc x b (num (x + b)) word wx (refl, refl, refl, refl, refl, refl, refl) (U.typed _ h) rx rb (plus _ _ h) refl
```

The same step now reads

```antt
R.plus x b wx h refl rx rb
```

The single `refl` proves that the temporary has the right type in both
frames and differs from locals 0, 1, 2, 5 and 9. The shared proof projects
these seven facts from one equality. It uses them to justify a recursive
return and a DP assignment followed by a continuation with the live
locals preserved. The caller still proves operand reads and arithmetic
bounds. Counting just handwritten scratch witnesses gives 133 → 19
(114 fewer). This measures author effort in the score proofs, not kernel
work or execution speed.

The `edits` audit relocates the Nonadjacent write and its subsequent read
together. Local 14 succeeds. Local 5 aliases a live word, 3 is Boolean
and 16 exists only in the target. Each must fail for its specific reason.
After restoring the input, both kernels replay the project in a fresh
cache. The audit checks the dependency reports for `plus`, `times`,
`minus`, `combine-code` and the two example claims for axioms.

### RIV-52 · One definition per shared challenge

The [manifest](mvp/ten_cases.py) supplies inputs, example answers, test
ranges, Scheme source paths and the names of the contract declarations.
The [runner](ten/README.md#run-the-checks) accepts a single case or the
whole suite. It records kernel-checked claims, measured MIR work and
pipeline durations separately. The optimizer receives the MIR table and
its admission proof. It never consults the fixture to choose an algorithm.

The development audit exercises two independent failure modes. If the
generated example drifts, the runner refuses it before checking. If the
manifest itself gives the wrong answer and the example is regenerated,
AnTT must reject the proof of Paths. The audit also corrupts the Digits
input, checks that Paths still works alone, and requires rejection of
both Digits alone and the suite. All edits happen in a temporary copy.

### Baseline before the fast command

One baseline run on an i7-1185G7, Linux x86-64, Python 3.13.5, Mixie
`d93166a`, Rattle `3237c1496`. Times are elapsed seconds. Cold means an
empty AnTT cache with tools already built. OS file caches and CPU load
can vary. Repeat locally before comparing performance.

| Proof project, 372 local + 144 imported modules | Seconds |
|---|---:|
| Cold check | 10.385 |
| Unchanged check | 0.115 |
| Add two theorems to one file and check the whole project | 0.224 |
| Recheck that file unchanged | 0.181 |
| Detect an incorrect operand in a dependency | 0.364 |
| Restore dependency and check project | 0.277 |
| Edited project again with a fresh cache | 11.634 |
| Independent two-kernel replay of that cache, including both new claims | 9.228 |

The representative edit adds five nonblank lines to
[TenExamples](src/TenExamples.antt). For Nonadjacent on [2,7,9,3,1],
apply the existing example lemma and discharge the fit check by reflexivity.
For Paths on (2,3), instantiate the grid bound and recursive execution
lemma, then lift that execution through `child` and `O.check`. The two
answers 12 and 10 are fixed in the types. Both named closures had no
axioms. The warm check reused 371 local modules. Changing Nonadjacent's
take branch to read local 9 in place of 12 invalidated
`TenScore.combine-code` through the imported dependency. The clean replay
uses a different cache from the failed probe.

These numbers measure checker latency for two examples of existing rules.
They exclude author time and do not estimate the cost of proving a new
recurrence. For RIV-55 record wall time from starting the new challenge,
files changed, hand-written proof steps, failed attempts, and separate
warm check and clean replay times. Compare equivalent edits as well as
the total cost of onboarding.

| Ten-program DP run, including generated certificates | Seconds |
|---|---:|
| Draft elaboration | 5.805 |
| Normalize output bodies, input bodies and local layouts | 0.938 |
| Reject altered digit threshold | 7.050 |
| Reject broken score rotation | 5.724 |
| Elaborate complete export | 5.031 |
| Both kernels and 92 named dependency checks | 10.750 |
| Native builds, Scheme comparisons, stress tests and interpreter counts | 2.477 |
| Total including overhead | **38.206** |

The ten-program run calls the production driver with temporary destinations.
The two negative tests and independent replay alone cost 23.524 s, about
62% of this run. Keep all three in the verification path. The ten-program
and whole-project runs have different roots, so their times are separate.

## Where the proof lives

```mermaid
flowchart TD
  RT["Future .rt pilot"] -. trusted frontend .-> Q["Rattle quoted CrateCode"]
  Q -. adapter still needed .-> F
  M["TenMIR / TenGrid · Function tables"] --> F["Exact source equality"]
  T["ten/*.mir · checked-in inputs"] --> F
  F --> A["MIRFront.Admitted · recover, validate, encode, recompile"]
  A --> P["DP.propose · AI.pass, affine analysis, emit MIR"]
  A --> I["DPInstall · match complete source or keep it unchanged"]
  P --> I
  S["Ten · mathematical contract and recursive execution"] --> L["DPLaw · same answer and arena"]
  R["DPArrayRun / DPGridRun · generated execution"] --> L
  I --> V["DPProof and DPInstall.checked"]
  L --> V
  V --> E["AnTT normal form → printed MIR → equality checked by both kernels"]
  E -. testing boundary .-> G["Python interpreter and GCC shared libraries"]
  H["Historical Scheme programs"] -. differential tests .-> G
```

* **Program identity.** Upstream `RattleLanguage.Syntax.Function` tables
  are authoritative for execution. [TenInputs](src/TenInputs.antt)
  pins the tables and [ten.py](mvp/ten.py) compares the checked-in text
  as AnTT expressions. [MIRFront](src/MIRFront.antt) recovers a restricted
  Words module. Admission checks validity, encoding and exact recompilation.
  Words is useful for structured analysis. Packed streams give a first-order
  representation for equality and executable producers. Keep those roles
  distinct. Neither representation supplies an independent specification.
* **Discovery and permission.** [DP](src/DP.antt) uses constant analysis
  and affine offsets to propose a suffix or grid schedule. Matching
  dependencies alone would also rewrite a grid that multiplies instead of
  adding. [DPInstall](src/DPInstall.antt) restricts installation to the
  ten source proofs. [DPProof](src/DPProof.antt) identifies the proposed
  outputs and checks re-admission and absence of calls. Changing a register
  layout can require a new proof even if the answer is unchanged.
* **Contract.** [DPLaw](src/DPLaw.antt) pairs checked executions with the
  same answer and unchanged arena. Replay uniqueness transports answer
  predicates. [DPTen](src/DPTen.antt) exposes them for the proposals.
  This permits a change of stack usage. Full effect-tree equality from
  [AIProgram](src/AIProgram.antt) is stronger in a different setting.
  A common interface should state which relation each pass supplies.
* **Export.** The driver decodes the normal-form printer, reconstructs
  the complete table including local counts and checks equality again.
  The kernels check AnTT terms with native nat, char and string extensions.
  The filesystem writer, C renderer, GCC and elapsed timings are outside
  this theorem. The Python interpreter counts executed MIR statements,
  not machine transitions. Chez supplies a separate historical oracle.

### Two traces through the same driver

| Stage | Paths | Nonadjacent |
|---|---|---|
| Input and model | [MIR](ten/paths.mir), [TenGrid](src/TenGrid.antt) with diagonal disabled | [MIR](ten/nonadjacent.mir), [TenMIR](src/TenMIR.antt) with task houses |
| Mathematical obligation | Count all horizontal and vertical walks for x+y ≤ 40 | [TenChoices](src/TenChoices.antt) proves attainability and maximality over nonadjacent selections, with an in-bounds slice and [Fits](src/TenSpec.antt) for all intermediate candidates |
| Recursive execution | TenGrid.run on decreasing fuel and both axes | [TenRun](src/TenRun.antt) reads the slice and calls both suffixes |
| Generated execution | [DPRow](src/DPRow.antt) splits the old and new row, [DPGridRun](src/DPGridRun.antt) proves the loop | [DPScalar](src/DPScalar.antt) shares return and assignment proofs, [DPArrayRun](src/DPArrayRun.antt) extends the processed suffix |
| Shared input and measured statements | (8,8) gives 12,870. 180,170 → 550 | Sixteen ones give 8. 37,467 → 263 |

For persistent artifacts run `make -C mir ten-dp`. Inspect
`out/ten-dp/src/Lib.antt` for source, exact and installed theorems and
`out/ten-dp/<name>/optimized.mir` for the printed program. The full run
also compared 12,923 native results and unchanged memory with the
[Scheme references](ten/reference.ss), plus 84 additional tests.

## Reuse upstream work for the .rt pilot

Rattle already quotes the MIR handed to verification. In the pinned
compiler, [quote_function](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/proving/quote/src/items.rt)
preserves generics, parameters, variables, result and body for ordinary
functions. [write_code](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/proving/prover/src/code/written.rt)
assembles a CrateCode with function IDs and declarations. The
[verdict](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/proving/prover/src/verdict/quoting.rt)
compares its quoted code with the proved code.

RIV-33 should first locate the quoted layer for Paths and establish how
to access it from the pinned build. This audit found the producer in source.
It has yet to confirm an externally consumable artifact. Preserve the ID
map and declarations. A two-argument .rt function need not match Mixie's
pointer-plus-two-words ABI. Check local numbering, guard semantics, calls
and overflow before adapting it. Reject unsupported cases. Prove any
normalization separately in RIV-35. The [source frontend](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md)
remains trusted even if that adapter is proved.

## Order of work

A second run took 38.102 s for the DP pipeline, 0.208 s for the edit
and 8.521 s for whole-project replay. Only the first item below has a
direct timing estimate. Other rankings are engineering judgments.

| Order | Change | Expected benefit and risk |
|---|---|---|
| 1 · RIV-54 | Add a local cached check of all input equalities, admission and installation | Avoid repeating 23–24 s of rejection tests and independent replay per edit, plus export and benchmarking. Low risk if clearly separated from release checks. |
| 2 · RIV-51 | Factor the repeated scratch-register proof in TenScore | All 19 arithmetic sites supply the same seven reflexivity proofs. Start with two scores, then count the obligations removed. Low risk with dual replay. |
| 3 · RIV-52 | Generate fixtures and case metadata from one definition | The same input exists in TenMIR or TenGrid and a .mir file. Shared cases recur in TenExamples and ten.py. Retain independent expected answers and source mutation tests. Medium risk of making the oracle circular. |
| 4 · RIV-50 | Give a new contributor a clean-checkout walkthrough | Keep source, generated modules and cached results separate. Low risk. Can proceed alongside implementation. |
| 5 · RIV-53 | Design a common pass interface after seeing compiler-emitted Paths | High potential impact, high risk of assuming incompatible notions of equivalence or baking in a synthetic ABI. |
| 6 · RIV-55 | Time an eleventh challenge | Validate savings against the same examples and record any new proof burden separately. |

Keep [Combined](COMBINED.md) as the executable self-application regression,
[packed projections](PROJECTIONS.md) as the compiler-generation regression
and [the bootstrap](STACK.md) as the native integration track. None is a
prerequisite for each local edit to the ten examples. Keep historical
Scheme sources as external checks. Treat generated web copies and
`out/` as derived artifacts. No proof experiment needs deleting to make
the ordinary edit loop shorter.
