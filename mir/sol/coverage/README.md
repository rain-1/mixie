# RIV-48 coverage of the original 220 programs

[Scorecard](scorecard.csv) · [Replay evidence](evidence.json) · [Original corpus](../../../challenges/tiers/corpus.ss)

**57 of 220** original programs have a replayed proof in at least one of the checked source representations. **12 of 220** have a checked source-to-target MIR transformation for a corresponding implementation. **163 of 220** lack formal coverage in this replay. The historical Scheme benchmark recorded 194 work wins, 16 no-saving results, two growth misses and eight declines. Every row appears in both denominators.

| Tier | Original | Scheme recurrence induction | Arena MIR installed | Words template installed | Any scoped proof | Unsupported |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Easy | 67 | 20 | 3 | 1 | 20 | 47 |
| Medium | 108 | 31 | 8 | 0 | 33 | 75 |
| Hard | 45 | 4 | 0 | 0 | 4 | 41 |
| Total | 220 | 55 | 11 | 1 | 57 | 163 |

Nine arena arrays also have Scheme recurrence certificates. Paths and Delannoy are the two additional rows. Climbing already appears in the 55 and has a separate checked Words transformation. The Frog Energy route proof, the Delannoy effect composition and the three sibling projects add scope or evidence to existing rows. The suffix-rule novel example and the grid-rule restart example are outside the original manifest.

## Reading the scorecard

The generator enumerates the original 60 new and 160 legacy entries with the original Chez loader. It checks every name, cohort, tier, family, profile, growth target and shared size against the raw Scheme archive. It identifies each original definition or named source entry. The recurrence and target effect columns group programs by the obligations a verified implementation would have to meet. The historical plan helps identify candidate schedules. Source-based overrides distinguish cases such as paired cursors, tree reconstruction, interval storage, evolving balance, and DAG traversal. For the 55 normalized recurrences the scorecard records the exported number of equations, largest call lag, largest observed input offset and live slot count. Those figures describe the extracted recurrence. The input profile describes benchmark workloads.

The inventory includes 55 fixed-state suffix rows, 26 grid or paired-cursor rows, 28 keyed rows, 23 ordered-index rows and 21 tree rows. The keyed, ordered-index and tree groups have no replayed proof coverage in this scope.

The corpus uses pure Scheme definitions and immutable inputs. The source effect column flags occurrences of pair construction, including intermediate lists. The target column describes required reads, private scratch state, writes, query order or output construction for the diagnosed schedule. For example, Reflect Tree requires a shape-preserving result tree, while Mirror Symmetry relates nodes from two traversals and returns a boolean.

- **Source and proof.** The 55 summary proofs tie an exact-integer and a separate signed-word scan to the exported equations. They trust Scheme normalization. Ten's recursive and optimized tables have task contracts on their stated domains. Arrays require a valid 65,536-word arena slice and task-specific arithmetic bounds, including evaluated losing candidates. The original grid theorems use a coordinate sum of at most 40. The arena inputs are hand-written, with bounded comparisons to the historical Scheme. Climbing adds an induction connecting a list-length transcription to the height recurrence tested in the Words demonstration. Frog Energy independently proves minimal legal route cost over natural heights.
- **Admission and transformation.** A generated SummaryWords scan can be accepted by the Words frontend and specialized to exact residual MIR. A general semantic bridge between the recurrence-to-scan law and the MIR specialization law remains open. Ten checks literal arena source identity and installation equality and establishes result and memory preservation. The separate Climbing Words template checks its exact input shape and proves both returning executions. The exact natural-number comparison covers heights through 45. Production Paths receives a Rattle verdict for its own emitted function. That production function has a different ABI and body from the arena table, and this snapshot stops at the source verdict.
- **Performance.** Scheme columns reproduce the historical common-size guest work meter, including collection costs. Unsupported formal rows keep their historical observations. A Scheme decline has no generated work. Arena MIR statement and call counts come from the interpreter at the shared input. Climbing's Words count is for constructed successful Rattle paths. The test counts report finite observations. These measures have different units.

## Which rule to add next

The first missing rule is a checked lowering from the **normalized suffix plan to the emitted MIR scan**. It would connect existing invariant proofs to exact loop execution, with input slice validity, live-slot rotation, guarded loads and an explicit arithmetic model. Forty-five summary rows currently have neither an arena installation nor the separate Climbing template. The nine arrays fitted to RIV-34's two-suffix template demonstrate the current boundary.

| Priority case | What it tests |
| --- | --- |
| `frog-energy` | Two recursive lags still require a third input item. Test both landing-height loads, absolute difference, and the sum for each candidate, including the losing candidate. The route theorem and 21,845 exhaustive comparisons plus seven explicit cases already supply independent checks. |
| `three-strides` and `stock-cooldown` | A third recursive lag and a multi-mode recurrence exercise different live state. Signed subtraction and the order used to choose maxima must agree with the arithmetic model. |
| `suffix-products` | The shared Scheme input already differs under native word arithmetic. Preserve the word contract and require an arithmetic-domain proof before making an exact-result claim. |
| `edit-distance` and `disjoint-paths` | The next two-axis rule needs two input reads per cell, data-dependent updates and real boundary conditions. `transpose-edit` needs a wider lag and `affine-gaps` needs live modes. RIV-36 covers the additive Paths and Delannoy stencils with bounded row storage. |
| `increasing-paths` and `disjoint-sum-pairs` | The first needs a topological dependency proof and preserves parallel-edge multiplicity in its adjacency structure. The second consumes a matching key and preserves the remaining multiset. The historical Scheme benchmark declines both. |

The [production adapter](../paths-adapter/README.md) and [rolling-row demonstration](../paths-pipeline/README.md) extend the Paths evidence beyond this snapshot. They concern the same corpus row, so the counts above stay unchanged. For signed Scheme inputs and exact counts, verify operation-level bounds or use an arithmetic representation that supports the original domain. A `Fits` premise on a hand-written arena input covers the instances it states.

## Reproduce

Run from the Mixie root. Use the clean sibling Rattle checkout at `3237c1496bb7566637d2bacf51c67d8c984d4e56`, the prebuilt release AnTT tools, the production verifier at `.tools/rattle`, Chez, GCC and Python 3.10 or later on x86-64 Linux. The source base is `f93e15e51625a3184f354fa4a41e021bfde41410`. The replay stages the three commits by ID into separate directories under ignored `out/`. Their mounts resolve to the original base inputs and the same pinned Rattle.

```sh
make -C mir doctor
python3 -B mir/sol/coverage/replay.py --prepare
python3 -B mir/sol/coverage/scorecard.py --evidence out/sol/coverage/replay-RUN/evidence.json --check
python3 -B -m unittest discover -s mir/sol/coverage
```

On a later revision, `--prepare` and `--siblings-only` use a local clone at the
recorded base under the outer run directory. The clone shares Git objects
and links the existing tools. This keeps later proofs out of the historical
measurements. The outer run receives a copy of the completed evidence.
Use the final printed evidence path for the scorecard check. To regenerate the CSV from the committed snapshot, run `python3 -B mir/sol/coverage/scorecard.py`. To verify that the recorded evidence also matches a fresh replay, compare the emitted and committed `evidence.json` byte for byte. `--prepare` runs the full `ten-dp`, `dp` and `stairs` builds. On the historical base the replay without that option uses those local build artifacts and still creates new caches for the named dependency reports. It requires the complete build reports and compares generated proposals with the full Scheme export. Each code path emits a new evidence snapshot only after the replay and its required checks succeed.

| Evidence | Replay and controls |
| --- | --- |
| Base Scheme summaries | 55 certificates, 495 named conclusions and 15,110 kernel items. 2,797 exact comparisons and 6,207 native word comparisons passed. Word results differed from exact integers in 18 cases, including `suffix-products` at the shared size. |
| Base Ten DP | 100 named conclusions and 13,015 kernel items. 14,292 native Scheme comparisons with unchanged memory plus 84 stress cases. The source decode-limit and emitted array-rotation mutations were rejected. |
| Base Climbing Words | The full integration replay checked 201 execution conclusions. At the shared length 16 both returning paths compute 1,597 and take 9,580 versus 20 transitions. The standalone list-length bridge rejects a mutant that takes the one-step child twice. The original demonstration also exercises shifted children, changed arithmetic, malformed images and seed bounds. |
| Base frog and Delannoy composition | The frog route minimum has a natural-height proof. The independent oracle caught the one-step-only mutation in 19,328 exhaustive cases. The max-for-min frog theorem mutation and the Delannoy unrestricted-effects mutation were rejected. |
| RIV-33 `94330702367b6f06aeb02f5bac6ee2bd646a0234` | Eight contract and eight production verdict conclusions. The altered axis result was rejected in the production theorem step. The separate reference frontend quoted Paths and declined the Words probe. |
| RIV-34 `5650478cbaae129857971c679f90dbe8287a82f6` | 30 conclusions and 12,790 kernel items. Rejected the wrong proposal, a memory read in the scalar score, and clobbering the live result. The generic rule allows modular intermediates if the specification does. |
| RIV-36 `a92e9ed6371b417a26ae7556a6912283bf7aa960` | 33 conclusions and 12,876 kernel items. Rejected excessive width, excessive arithmetic budget, multiplication, strict instead of wrapping addition, and a mismatched source. Installation needs a proved rule and checked invocation bounds. |

The logs include per-declaration dependency reports with `axioms: none` from fresh objects replayed through both kernels. Under the printed run directory see `summary.dependencies.txt`, `arena.dependencies.txt`, `extra.dependencies.txt`, the sibling checker logs and the nested Paths contract and verdict dependency files. The extra replay checks 14 named conclusions across Climbing, Frog Energy and Delannoy composition over 16,685 items. The full stock production cache loads the pin's `Prim.Axiom.ac` and `Prim.Axiom.lem`. The selected contracts, theorem and quotations have empty transitive axiom dependencies. The kernels, their enabled nat, char and string extensions, and the imported MIR semantics define the proof boundary. Scheme translation in the summary track and contract lowering in the production track are trusted. Native tests exercise the C renderer, GCC and runtime. Domain conversions, signed overflow, resource failure and successful MIR execution are scoped by each named contract.

The supplementary Scheme audit runs with `PATH="$(realpath ../rattle/antt/target/release):$PATH" python3 -B mir/dp/audit.py`. It rejected mutations of the seed, transition, observation, source equation, slot index, residual instruction and two premature fixed points. Its small source MIR, residual MIR and native probes complement the induction. The historical work archive was recomputed and matched byte for byte with `make tiers-test`.
