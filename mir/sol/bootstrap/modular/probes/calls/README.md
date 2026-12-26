# Verification subprocess audit

Run against the integrated bootstrap and its pinned tool environment. The scratch
path must be new. Cold and restart share one store within the direct run.

```sh
taskset -c 5 python3 modular/probes/calls/run.py "$BOOTSTRAP" "$SCRATCH/direct" direct
taskset -c 5 python3 modular/probes/calls/run.py "$BOOTSTRAP" "$SCRATCH/fast" fast
```

The Python audit hook observes subprocess launch arguments from the real
verifier. The probe checks the joint audit log for both kernel executions and
inspects the final cache for temporary probe objects. The verifier also checks
the exact object manifest against its pins. The hook covers Python-launched
subprocesses. It does not instrument descendants inside the AnTT binaries.
