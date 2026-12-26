# Fresh-client eligibility

Stock is the default. The explicit experiment chooses Take and Offsets for
the new kernel and Offsets for the proved kernel, as frozen in PROTOCOL.md.
If a candidate in that set is ineligible, the entire arm runs stock. The
budget is measured in bytes of the actual generated AnTT sources. The
stock edit loop and separate trace arms keep their existing entry points.

Snapshot the original InstrTable graph with `source_graph(table)` and
pass the current `prepare_clients.environment()` to `select`. Supply the
exact candidate source bytes from generation or the source store and the
effect classification for each candidate. The policy requires the reviewed
graph, checker, library, native extension, generation environment, rewrite
recipe and typed substitution control. Unknown effects and effects other
than pure are ineligible. These checks cover only the frozen InstrTable
graph and the two reviewed AnTT modules.

Use the same graph snapshot and candidate bytes for linking into a fresh
scratch build. Run `check_selected(selection, verify)` with a verifier
that checks the requested stock or specialized build and returns exactly
`True` only after a complete stock-kernel audit, including the selected
laws and client claims. Propagate verification errors to the experiment.
Keep source reuse at the byte level and obtain a fresh verdict for every
run. Selection itself performs no elaboration, linking, or verification.

The original experiment's complete manifest remains in the historical
archive. The live policy uses [reviewed receipts](probes/review.json) for the
current generator hashes. [Rebuilding them](probes/review.py) replays both
kernels, compares source, object, parents and claim identities to the
archive, and checks that the direct generator emits the very same bytes.
The new direct arm has a separate source cache key and does not change the
selection policy.
