# AnTT literal checker MIR trace

The AnTT proved kernel calls `chars::all_scalar` when inferring the type of a string literal and when checking a value gathered as text. This specialization selects the case of two UTF-32 scalar candidates. The candidates remain arbitrary `u64` values, so the residual still checks both for surrogates and out-of-range values. In Rattle, the routine is in `antt/kernels/proved/kernel/src/chars.rs` and its call sites are in the adjacent `native.rs`.

From the Mixie root, run:

```sh
python3 mir/sol/checker-trace/run.py
```

The runner expects the sibling `rattle` checkout and the `nightly-2026-08-15` toolchain from its `antt/rust-toolchain.toml`, with the locked Cargo dependencies cached locally. Use `--rattle PATH` for a different checkout location. The reference replay used Rattle commit `3237c1496bb7566637d2bacf51c67d8c984d4e56` on `x86_64-unknown-linux-gnu`. The build invokes Cargo with `--emit=mir` on the full `antt-proved-kernel` crate. Use `--dump-mir PATH` to retain that compiler output. The runner regenerates and byte-compares `trace.txt` and `residual.rs`, then links a differential executable directly against the same crate build.

## Specialization boundary

- The static input is the vector shape. `Vec::len` yields 2 and the two successful index operations select `first` and `second`. The index comparisons give the taken loop branches for indices 0, 1, and 2. Both checked `usize` increments succeed. The trace uses a 64-bit `usize` model.
- `is_scalar` is specialized from its own MIR blocks with a symbolic word. Those blocks cover `word < 55296`, `55296 <= word <= 57343`, and `word > 57343` with the final test `word < 1114112`. These comparisons partition the full `u64` domain.
- The residual returns `true` for a normal return and `false` for `Stop::No(INVALID_LITERAL)`. The specializer checks the MIR of `want`, `refuse`, and `stop` against the specific wrapper it models. It treats boxing and `resume_unwind` as implementing that typed refusal, assuming successful allocation. The residual short-circuits on the first invalid word. The differential executable rethrows any unexpected unwind.
- The specializer recognizes the local MIR subset needed here. It interprets supported operands and terminators and fails on unsupported reachable instructions. It relies on rustc emitting well-formed MIR and interprets compiler-checked local ownership as value flow. `Vec::len`, in-bounds indexing, and the standard unwind primitive are modeled library operations. Full kernel execution and general MIR import are outside this trace.

The differential replay covers the Cartesian product of threshold and `u64` boundary values, every Unicode code point in each position, and deterministic samples across the `u64` and near-Unicode ranges. The trace covers the reachable loop blocks on success, both refusal exits, and every branch of `is_scalar`. The concrete replay tests those behaviors against the upstream Rust routine. It samples the full-width input space, while the symbolic comparison partition explains the residual's behavior for any pair of words.
