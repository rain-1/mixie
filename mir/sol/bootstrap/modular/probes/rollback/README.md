# Switching staged generators and rolling back

The probe starts with a fresh incremental store and uses a separate verifier process and work directory for each event. The fast arm uses the old staged generator. The direct arm uses the new staged generator. Both arms share the same verified object store for the duration of the probe.

| Step | Mode | Event | Generated-source hits | Restored objects |
| --- | --- | --- | --- | ---: |
| 1 | fast | cold | none | 0 |
| 2 | direct | restart | none | 180 |
| 3 | direct | proof | Offsets, Take | 179 |
| 4 | direct | cold (rollback) | Offsets, Take | 180 |
| 5 | fast | restart | Offsets, Take | 180 |

The restart into direct generation exercises source cache isolation while restoring every object from the cold graph. The proof edit changes one object digest. The rollback selects the original cold inputs in a fresh work directory while retaining the shared store. Switching back to fast reuses the generated sources stored by the original fast invocation.

The runner checks each row's object and project-source pins, statement and law digests, graph counts, and shared toolchain identity. It also checks the actual audit log for the new and proved kernel passes, a successful verdict, and axiom-free evidence for 24 public claims and six staged laws.

From the bootstrap directory with the integrated toolchain environment loaded, run the probe against the integrated checkout. Supply a scratch directory that does not exist yet.

```sh
taskset -c 5 modular/probes/rollback/run.py \
  "$ROOT/mixie/mir/sol/bootstrap/modular" "$ROOT/p10-rollback-$(date +%s)"
```

[evidence.jsonl](evidence.jsonl) records the complete verifier response per step, plus elapsed wall time in nanoseconds.
