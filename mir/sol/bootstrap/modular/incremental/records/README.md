# RIV-242 · AnTT cache record restoration

Replay the ten-project stock frontend for cold → proof, proof → offsets,
and offsets → common. For each transition, pair four arms in each of
three rotations on CPU 3. Use a fresh cache and identical private source
copies per arm.

| Arm | Files copied from previous snapshot |
| --- | --- |
| Objects | Flat `.oantt` files |
| Full | All regular cache files |
| Auxiliary | `judged` and the files under `records/`, including nested `.oantt` files |
| Empty | No files |

The restore timer measures cache construction including traversal and
copying. The frontend timer sums CPU across the ten sequential
`antt check -j 1` invocations. Source staging and post-check object
verification are outside both timers. Byte counts are logical file
sizes. Each row is emitted only after the resulting cache's complete flat
object union matches the pinned names and SHA-256 digests in
[`scale/pins.json`](../../scale/pins.json). The auxiliary metadata is
an experimental input. The output comparison reads the objects directly
and takes its expected identities from the repository pins. This
experiment measures frontend work and object identities.

From the bootstrap directory with the scale environment loaded, run:

```sh
taskset -c 3 python3 modular/incremental/records/measure.py \
    "$ROOT/scale-ref2" "$ROOT/i9-records-new" > records-trace.jsonl
```

The pinned transitions retain 176, 175, and 175 byte-identical objects,
respectively, out of 177 in each target union. The runner records all
per-project timings and the target identity in [the raw trace](trace.jsonl).

This run used the release AnTT executable with SHA-256
`be9ada23bb0a9af483c06be207f536ea835bbaa9b09f9311433f66bed7923874`
and scale pins with SHA-256
`9a5db6ccfdc55219eaff25761cba8213844196573bcfff21f8799fc7d3814f47`.

## Results

Timings are medians of the three rotations.

| Target | Arm | Bytes restored | Restore CPU (ms) | Frontend CPU (s) |
| --- | --- | ---: | ---: | ---: |
| proof | objects | 13,286,952 | 24.4 | 1.115 |
| proof | full | 25,393,864 | 45.9 | 1.034 |
| proof | auxiliary | 12,106,912 | 26.1 | 5.256 |
| proof | empty | 0 | 4.4 | 11.694 |
| offsets | objects | 13,286,952 | 27.1 | 2.085 |
| offsets | full | 25,393,870 | 45.1 | 1.956 |
| offsets | auxiliary | 12,106,918 | 24.1 | 6.100 |
| offsets | empty | 0 | 4.2 | 12.834 |
| common | objects | 13,286,964 | 25.6 | 2.183 |
| common | full | 25,393,927 | 51.8 | 2.292 |
| common | auxiliary | 12,106,963 | 28.8 | 7.024 |
| common | empty | 0 | 4.6 | 13.163 |

All 36 samples matched all 177 target object identities. Restoring only
objects avoided copying about 12.1 MB of auxiliary data per sample. The
full restore saved 138, 133, and 91 ms of frontend CPU
relative to objects alone, using the median paired difference for proof,
offsets, and common. Auxiliary records alone saved frontend CPU relative
to an empty cache in every pair.

Other experiments ran on the same host during this run. The reported CPU
times exclude scheduler wait and may still reflect shared host contention.
