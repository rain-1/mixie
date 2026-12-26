# Deriving batches for structural natural-number folds

`generate.py` takes the original checked module, a declaration name and a
width from 2 through 16. It appends `<name>-batch` and
`<name>-batch-law`. The latter quantifies over every list in the same
module that defines the original function. A full-width branch composes
the step with one recursive call on the remaining tail. Short inputs
use the original function. For a full block the law applies congruence
to the induction hypothesis under that composition. The fallback proof
is reflexivity.

## Supported declarations

The signature and two equations occupy three lines at module scope.
Blank lines and line comments are accepted between them. The signature
starts with `abbrev` or `abbrev pub`.

```text
abbrev pub f : List ℕ → ℕ
f [] = BASE
f (head ∷ tail) = STEP
```

Names use ASCII letters and digits with optional hyphen-separated
segments, starting with a letter. Expressions up to 512 characters
use decimal literals, `zero`, `suc`, `+`, `*` and parenthesized
subexpressions. The step may use the head and must have exactly one
direct `f tail` application. The original AnTT arithmetic grouping is
preserved when substituting the application. The module must provide
the list and natural-number names used in the signature. The generator
adds missing `std.Path` imports for the proof.

The Python API is `derive(source: str, name: str, width: int) -> str | None`.
An unsupported declaration or output naming conflict returns `None`.
The CLI emits the original source in that case and reports the fallback
on stderr. It writes to stdout on success, so supply a separate output
path and elaborate the generated module in its project. Kernel acceptance
is the validation boundary, including imports and name resolution.

```sh
python3 mir/sol/bootstrap/derive/folds/generate.py INPUT NAME WIDTH > OUTPUT
python3 mir/sol/bootstrap/derive/folds/check.py
```

The check uses the pinned AnTT tools and standard library mounts from
`instrtable`. It copies the real `Bytes` source into a scratch project
and tests length at width 16, little-endian value at width 8 and a
weighted fold with a nonzero base at width 2. Both stock kernels replay
all three laws with no axioms. The check rejects a changed coefficient
under the unchanged proof and checks 16 unsupported recognizer inputs.
The [replay output](results.txt) records the audit. No client call sites
or performance results are included.
