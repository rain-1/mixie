# Executing imported production MIR

Run `make -C mir source-specializer` using the toolchain in the
[bootstrap instructions](../README.md). Inspect `out/specialize2/lowering.json`
for the compiler ID, operations and functions per linked harness, tested
priority operations, residual count and remaining assumptions.

[The machine](machine.py) lowers blocks, loops and indexed exits to
absolute jumps. Branches and switches select a program counter. Direct calls
use linked function IDs and create fresh register files. Storage cells are
distinct from immutable aggregate values. An element address denotes a cell
and an index, so copies of a pointer still refer to the same storage. Writes
replace values in that storage. Bad tags, unreachable statements,
out-of-bounds operations, static writes and strict arithmetic overflow stop
execution. The source program handles ordinary B1 refusal and overflow codes.

[The checks](check.py) load the same artifacts used by production Rattle.
They execute the original interpreter and projection cases, analysis and
emission tests, then invoke the imported emitter directly on the native
requests. The comparisons include the returned count, every emitted word
and the entire unused suffix. Isolated operations exercise both ordinary
and rejecting paths. [A separate client](../unseen) changes enum layouts
and program structure.

This is a Python execution backend for compiler-produced, type-checked
inputs. The subset includes u64 slice range arithmetic, known type arguments,
nonnegative i32 counters and aligned word arrays. A zero-sized slice may
carry a dangling sentinel. Allocation-relative addresses do not implement
arbitrary pointer casts. The machine relies on the compiler for lifetimes,
layout validity and alias checks. Aggregate tags and fields have structural
semantics. The test corpus exercises reachable operation kinds, without
exhausting operand combinations or control paths. This backend does not
yet translate the specializer into a B1 program that can consume itself.
