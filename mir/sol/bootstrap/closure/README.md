# Full optimizer certificate dependency closure

The driver measures stock AnTT replay of the full [portable optimizer certificate](../../next/certificate/README.md). It starts at the eight certificate conclusions and the checked ELF image declaration. It keeps the original module artifacts byte for byte and creates an independent directory containing the least set of those artifacts closed under stock replay's module requirements.

From the Mixie root, use the same release AnTT binaries that wrote the bundle's checked artifacts. Set `BUNDLE` to an exported certificate bundle and `WORK` to a new scratch directory.

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir "$WORK"
export ANTT_CACHE_DIR="$WORK/full"
(cd "$BUNDLE/projects/Build" && antt check --step-limit 400000000000 -j 4 src)
(cd "$BUNDLE/projects/LoadedOptimizer" && antt check --step-limit 400000000000 -j 4 src)
python3 -B mir/sol/bootstrap/closure/check.py "$ANTT_CACHE_DIR" "$WORK/replay"
```

Use absolute paths for `BUNDLE` and `WORK`. A dedicated cache prevents stale files from unrelated source revisions from entering the baseline. The portable certificate entry point still verifies the bundle inventory and the equality between the on-disk ELF and the normalized image.

The manifest records the target declarations, their compiled interface and body hashes, the transitive kernel-item directory graph, and the retained and omitted artifact paths. The artifact graph includes both `import` and `saw` header edges because stock replay requires those modules, and all external references of every item in each retained artifact because stock replay admits whole modules. The least closed set follows from reachability from the target modules under these edges. The item graph is smaller because it starts at the declarations themselves. It follows both body and statement dependencies and includes any jointly admitted items recorded by ADR2. A declaration-level replay format could further reduce the inputs.

Both stock kernels replay the baseline and reduction with identical limits, native extension settings, and axiom allowlists. The driver requires each target's reported statement hash and dependency count to agree across replays and requires each target to be axiom-free. Native-answer counts differ between kernels and must remain stable within each kernel. The artifacts supply identical target interface and body hashes. Each cold measurement requests eviction of that variant's artifact pages through Linux `POSIX_FADV_DONTNEED`. The immediate warm measurement reruns the same command in a fresh process. Cold eviction is advisory and the warm sample can still include disk reads. Neither timing includes surface elaboration or building the manifest. Each variant should be run on an otherwise idle machine for reliable comparisons.

## Clean-cache inventory

The full optimizer certificate produced 2,112 module artifacts with 126,465 directory items and 280,587,042 bytes. The reachable whole-artifact set contains 2,088 modules with 126,417 items and 280,186,591 bytes. Thus the manifest removes 24 modules, 48 items, and 400,451 bytes from the clean baseline. The small item reduction bounds the likely benefit of whole-artifact pruning.

## Review the replay evidence

After a complete run, generate the compact record with

```sh
python3 -B mir/sol/bootstrap/closure/summary.py "$WORK/replay/manifest.json"
```

[This run](results.json) used four jobs per kernel on a shared machine.
Some runs overlapped other checks. Each cell has one observation, so use
the times as diagnostics only. Both kernels also rejected a negative
control containing only `Build.Checked.oantt` because its list dependency
was missing.

The nine targets reach 91,063 directory items. The 35,402 items outside
that graph are candidates for investigation. They do not establish a reduction
in checker work. An item-level experiment must account for the admitted
environment and preserve every target judgment. The stock whole-module
replay still checks 126,417 items.
