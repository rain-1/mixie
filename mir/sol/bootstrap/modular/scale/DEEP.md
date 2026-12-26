# Independent deep-root checks

From the bootstrap directory, run the verifier with a fresh work directory
and a configured production InstrTable copy.

```sh
python3 modular/scale/deep.py /path/to/fresh-work /path/to/instrtable
python3 modular/scale/test_deep.py
```

The supplied InstrTable should have its native and std mounts set to the
same library locations as `reuse/definitions.py`. The verifier copies
the production sources for MirSem, Heap, CoreCalls and SegCert. It wires
their cross-project mounts inside the scratch directory and uses a fresh
cache for each root. Stock AnTT elaborates each source tree with `-j 1`.
Stock AnTT Core checks each resulting cache with `--kernel both -j 1`
and reports the dependency closure of two named public theorems per root
using `--show`. Each theorem must report `axioms: none`.

The run in [deep.json](deep.json) checked 108, 77, 138 and 127 modules
respectively. The independent caches contained 450 module instances and
163 distinct module names. Every overlapping object was byte-identical.
Counts vary by root because the checker loads dependencies reached by
the root's sources. In particular, Heap does not import the whole
MirSem tree and SegCert does not import the whole CoreCalls tree.

The CoreCalls audit log was 10,654,672 bytes for two theorem reports.
Retain full logs for inspection and use the signature keys for compact
comparisons. SegCert's binary simulation theorem alone had 1,572 other
items in its report.

The receipt hashes the relative source paths and contents, the complete
object maps, and the reported public signatures. The two theorem reports
per project provide targeted axiom checks over their dependency closures.
