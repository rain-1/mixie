# A compiler generator for two bounded interpreters

From the repository root, replay the [recorded stage bytes](stages.json.xz)
with Python 3 and the standard library.

```sh
python3 -B mir/sol/bootstrap/freeze/replay.py
```

This checks the manifest against [results.json](results.json), runs the
stored generator on both interpreters and executes the returned compilers
on six programs. It compares all emitted words with the recorded outputs.
For a fresh build, runtime comparisons, negative controls and proof replay,
use the [pinned toolchain](../../../WORKFLOW.md) on Linux.

```sh
export PATH="$PWD/../rattle/antt/target/release:$PATH"
mkdir -p out/expanded/temp
export TMPDIR="$PWD/out/expanded/temp"
make -C mir source-futamura
cat "out/sw4/$(cat out/sw4/latest.txt)/results.json"
```

Each run writes a fresh directory. Compare the manifest digest across
runs. The native driver and local compiler have separate fingerprints.
The bundle is LZMA-compressed JSON mapping file names to base64 bytes.
The function `bundle(path)` in [replay.py](../freeze/replay.py) packs a run.

## What runs at each stage

S is [project.rt](project.rt) with its linked helpers, built both as a
diagnostic native driver (`--unproved`) and a 6,759-word MIR graph.
I is an interpreter image, P is a client program. Runtime inputs and
memory stay dynamic throughout.

| Projection | Construction | Result |
| --- | --- | --- |
| First | Native S(I, P) | Linked B1 residual target |
| Second | Native S(S, I), then run the returned graph on P | Compiler with I fixed, then target |
| Third | Native S(S, S), run that graph on I, then run its output on P | Generator, compiler, target |

[run.py](run.py) freezes the generator before importing the interpreter
modules and both compilers before importing the client suites. The host
supplies buffers and executes returned graphs on the Python MIR machine.
Rattle specializes control on the bound image tag and stores the operand
in a closure with its graph and exact lengths. For an interpreter, Rattle
[prepares a template](../template/template.rt) with holes for program words.
The compiler still runs Rattle binding-time analysis and emission when P
arrives. This scheme supports the linked graph and B1 representations,
with at most 1,024 interpreter words and 32 word-only static slots.

## Observations and proof boundary

The 13,521-word generator folded one test and removed 71 live slots from
consideration. Both compiler graphs folded two tests and marked 69 slots
dead. The generated and direct compiler images matched byte for byte.

| Interpreter | Compiler words | Programs | Cases | Static branches folded | Dynamic branches retained |
| --- | ---: | ---: | ---: | ---: | ---: |
| Accumulator | 7,429 | 3 | 15 | 50 | 3 |
| Two-word stack | 7,678 | 3 | 13 | 66 | 3 |

All three paths emitted identical bytes per program. The linked targets
matched both B1 interpretation and independent expected results over
the entire 65,536-word arena. All 14 failed executions preserved memory.
Controls reject swapped operands, truncation, changed graph control and
altered templates. [Resource tests](../limits4/README.md) exercise short
buffers at measured boundaries.

[Five AnTT claims](../composition/README.md) compose successful calls under
a one-step specialization law and explicit readiness assumptions. Both
kernels checked them with zero axioms. The comparisons above test concrete
instances. The [later specialization proof](../producer7/README.md) derives
the packet and execution equations for the pinned lowered producer.
Native toolchain correctness and general resource sufficiency remain open.
