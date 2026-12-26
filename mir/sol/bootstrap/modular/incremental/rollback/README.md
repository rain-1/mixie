# Incremental rollback exercise

Run from the bootstrap directory with the pinned toolchain in the environment.
Use a fresh work directory. The optional pilot store is copied into that
directory before the exercise. Omit the seed option to start with a cold store.

```sh
taskset -c 0 python3 -B modular/incremental/rollback/exercise.py \
  "$ROOT/mixie/mir/sol/bootstrap/modular/incremental/verify.py" \
  "$ROOT/i14-rollback-run" --seed "$ROOT/inc-pilot/state"
```

The exercise checks stock, applies the proof edit, and returns to the original
stock graph. Before rollback it damages the original InstrTable object in the
private store. The verifier must miss that object, rebuild it, and publish
bytes that match its original digest. The exercise then switches to staging,
restarts staging, and switches back to stock using the same store and
toolchain identity.

Each invocation checks the hit count against digest-valid blobs present
before verification. It also checks the output cache against the pinned
graph, the public claims and staged laws against their pins, and the audit log
for both kernel passes over the full graph. The staged restart must reuse
both generated sources. Every stock invocation must report zero generated
source hits and zero staged laws.

The seeded run on kbld.uk restored the following objects:

| Step | Restored | Elaborated | Source hits | Staged laws |
| --- | ---: | --- | --- | ---: |
| Original stock | 177/177 | None | None | 0 |
| Proof edit | 176/177 | InstrTable | None | 0 |
| Stock rollback with damaged blob | 176/177 | InstrTable | None | 0 |
| Switch to staged | 173/180 | InstrTable | None | 6 |
| Staged restart | 180/180 | None | Offsets, Take | 6 |
| Return to stock | 177/177 | None | None | 0 |

All six invocations checked 24 public claims and passed both kernel audits.
