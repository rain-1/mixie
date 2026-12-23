# Self-application and the ten rolling programs

Run `make -C mir expanded-self` with the [pinned tools](../../WORKFLOW.md)
and GCC. The driver prints a fresh directory under `out/expanded/`.
`generations.json` records the seed and rebuilt optimizer. `returned.json`
contains the ten results read at the cursors returned by the rebuilt
program. The generated AnTT projects and `kernels.txt` accompany them.

## Two uses of the same entry point

[The entry](entry.word) replaces slot zero of the 15-function
[Combined](../../COMBINED.md) optimizer. The other slots keep their
numbers. The driver forms the original table from the Words source and
the existing analyzer and recurrence helper. The seed consumes its own
7,018-word image with trial budget 3. This takes the large-module path
for admitted inputs of 513 through 16,000 words. The analyzer folds one
branch, taking the branch count from 168 to 167. The driver decodes the
returned words, recompiles them and supplies the rebuilt image to that
program. The second self-run returned identical words.

The ten clients use the small-module path. The host evaluates
`DP.analyze` on each canonical input and constructs a [recipe bank](recipes.py)
from the input words and schedule codes. No optimized table is used to
construct this bank. The loader places it at word 16,384, after the input
region and below the high output half. Word zero holds the available
output capacity. Word 16,383 holds the caller's schedule witness. The entry
requires an exact match to the record's plan (1 for suffixes, 2 for an
ordinary row, 3 for a row with a saved diagonal).
The loader must supply this trusted bank afresh after
using the same arena for the large-module path, which uses that space as
scratch. The entry accepts one canonical input per distinct length and
compares every source word before writing. Unknown small inputs return
zero. This entry specializes the ten historical clients. It has no
general-purpose parser for untrusted recipes.

- For the eight scans, the entry reads the score fields from the actual
  source. It changes each terminal return into an assignment to local 16,
  rotates the window and initializes both accumulators from the input seed.
- For the grids, the entry expands a cell template 40 times with descending
  register and column numbers and then emits the 40 initializers. The
  Delannoy cell adds the saved diagonal.

The driver compares the exact high-arena output with the independent
`DPInstall.optimize` result. It also decodes the observed words in AnTT,
checks installation, and runs each resulting client on its shared case.
The schedule, capacity, budget, changed-source and [arena tests](bank_audit.py)
require zero and an unchanged arena on refusal. A rejected input may
leave a previous output in place, so consumers must check the cursor.

## Proof boundary

Both kernels replay the seed image and compilation, all ten installation
proofs, and four conclusions for the rebuilt optimizer. [Reuse](Reuse.antt)
transports successful recursive MIR runs in both directions for every
invocation, preserving the initial and final memory, result and stack
allowance. This follows from checked abstract interpretation of the exact
seed and returned images. The fixed point is checked separately.

The executions producing these candidate images use the GCC rendering
of the MIR. The proof checks their contents and semantic reuse. It does
not derive these executions from the full initial arena in Rattle.
`make -C mir dp-producers` separately proves physical emission and
readback for the [specialized suffix emitters](../window-producer/README.md)
and [staged grid copier](../row-producer/README.md). Those proofs cover
their respective producer implementations. The dynamic recipe loop above
has differential and mutation tests.
