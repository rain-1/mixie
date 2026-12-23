# RIV-59 reference frontend pilot

From the Mixie worktree root, with the pinned sibling Rattle build from
[the workflow](../../WORKFLOW.md), run

```sh
python3 -B mir/sol/frontend/export.py
```

The command prints the path of a fresh run under `out/sol/frontend/`.
Each `.mir` contains the unmodified AnTT normal form of
`accepted c.definitions`, including function IDs, types, and bodies.
[The probe](Probe.antt.in) uses the empty core and dependency-free client
construction from [the Paths probe](../../passes/Reference.antt.in).
Each file is compiled as a separate client crate. The companion
`.words.txt` files record the original ID, the name from the compiler's
item table as bytes, and the result of `MIRFront.recover [ f ]` for each
emitted function.

### Observed MIR

Locals count the `variables` field, excluding parameters. The storage
column counts syntactic `with_storage` scopes and pointer-typed locals.
Comparisons have no arithmetic mode. Repeated recursive targets represent
separate call sites.

| Source / function | ID | Parameters → result | Locals | Storage | MIR operators | Recursive targets | Words recovery / first unsupported construct |
| --- | ---: | --- | ---: | --- | --- | --- | --- |
| countdown.rt / countdown | 2 | `u64 → u64` | 25 | 4 scopes, 8 `non_null`, 1 `raw_pointer` locals | `eq`, `sub strict` | countdown (2) | Refused at `block` → `with_storage 2` |
| parity.rt / even | 2 | `u64 → bool` | 25 | 4 scopes, 8 `non_null`, 1 `raw_pointer` locals | `eq`, `sub strict` | odd (3) | Refused at `block` → `with_storage 2` |
| parity.rt / odd | 3 | `u64 → bool` | 25 | 4 scopes, 8 `non_null`, 1 `raw_pointer` locals | `eq`, `sub strict` | even (2) | Refused at `block` → `with_storage 2` |
| factorial.rt / factorial | 2 | `u64 → u64` | 29 | 5 scopes, 9 `non_null`, 1 `raw_pointer` locals | `eq`, `sub strict`, `mul strict` | factorial (2) | Refused at `block` → `with_storage 2` |
| fibonacci.rt / fibonacci | 2 | `u64 → u64` | 36 | 7 scopes, 11 `non_null`, 1 `raw_pointer` locals | `lt`, `sub strict`, `add strict` | fibonacci (2), fibonacci (2) | Refused at `block` → `with_storage 2` |
| gcd.rt / gcd | 2 | `u64, u64 → u64` | 29 | 6 scopes, 10 `non_null`, 1 `raw_pointer` locals | `eq`, `rem strict` | gcd (2) | Refused at `block` → `with_storage 4` |

For every Words refusal, the first unmatched statement is the function
body's outer `block`. Its first nested statement is the `with_storage`
shown in the table. [The current recognizer](../../src/MIRFront.antt)
recognizes a block of the arena's loop shape and has no `with_storage`
case. Each refusal was computed on the original function record.

`malformed.rt` ends before the closing `}` of the function body. The
first unsupported construct is that unterminated body. The frontend emits
`refused (RattleReference.Prelude.Failures.invalid "a syntax error")`,
which the driver requires and saves to `malformed.refused.txt`.

### Replay record

- Mixie base `e6a7406220dac7537133667b02e68d68594a0752`.
- Clean sibling Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`.
- The export command above took 14.332 s with a fresh AnTT cache. It
  wrote five MIR files with six function records, six matching Words
  results across five sidecars, and one frontend refusal. Each
  `report.md` records the checked-out revision, pins, and elapsed time.
- Replacing the AnTT process with a stub that exited zero with empty
  stdout made the driver exit 1 with `countdown.emitted: antt produced
  no output`. The same test with `accepted []` exited 1 for an empty
  definition list. Neither attempt published a run.

The observations concern the reference frontend evaluated by AnTT
with the pin's native extensions. Source execution, proof of source
behavior and overflow bounds, and correspondence with the production
verifier's quotation remain open. The production quotation is tracked
in [RIV-33](https://linear.app/river000/issue/RIV-33/compile-recursive-paths-from-a-rt-file-and-capture-the-emitted-mir).
