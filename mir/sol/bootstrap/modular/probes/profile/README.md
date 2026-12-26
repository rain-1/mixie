# AnTT generation subprocess profile

Run from `mir/sol/bootstrap` after sourcing the scale toolchain environment on kbld.uk.

```sh
scratch=$(mktemp -d "$ROOT/p3-profile.XXXXXX")
mkdir "$scratch/tmp"
export TMPDIR="$scratch/tmp" ANTT_CACHE_DIR="$scratch/default-cache"
taskset -c 3 python3 modular/probes/profile/run.py "$scratch/run" \
    "$ROOT/inc-data1/0/fast" > "$scratch/observations.jsonl"
```

The script calls the staged preparation path and measures cumulative CPU for the host and reaped child processes around each actual probe command. Environment fingerprinting and fixture initialization are outside the timer. Preparation includes cache inventory for the diagnostic, source materialization, probe calls, and generated-source publication. The next elaboration is an InstrTable `antt check -j 1`. Every arm uses private directories. For edited events, both arms import the same whitelist of prerequisite object candidates from the preceding event of the existing scale run. Generated-source entries use the preceding event's identities and independently pinned FastTake and FastOffsets bytes. Production artifact lookup and AnTT cache validation govern reuse.

The paired intervention suppresses only probe-to-table cache copies. This can move work into a subsequent probe as well as into table elaboration. The raw rows report objects first copied from each probe and their byte-digest stability across table checking. Byte stability alone does not distinguish an untouched file from a byte-identical rewrite. CPU differences come from one pair per event and include run-to-run variation.

## CPU on kbld.uk

Source revision `492c514`. Values are milliseconds; each `check` column is one command, and `nf` totals one query for Take and four for Offsets on a miss.

| Event | Return objects | Take check | Take nf | Offsets check | Offsets nf | Prepare | Next check |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| cold | yes | 2154 | 104 | 195 | 439 | 2941 | 2998 |
| cold | no | 2183 | 103 | 2045 | 409 | 4751 | 4708 |
| offsets | yes | — | — | 199 | 427 | 661 | 2973 |
| offsets | no | — | — | 190 | 436 | 659 | 2973 |
| common | yes | 206 | 102 | 210 | 427 | 1007 | 2980 |
| common | no | 214 | 104 | 216 | 437 | 1031 | 2964 |

The cold Take probe returned 37 prerequisite objects and Offsets added one. All 38 retained their bytes through table checking. AnTT explicitly reported loading Bytes and Checksum from cache in the cold production arm. Suppressing returns increased cold Offsets check CPU by 1.850 s and the next check by 1.710 s. A change that eliminates the cold Take probe while also losing its prerequisite objects would therefore shift some of its apparent savings into later checks. The measured penalty is for suppressing both probes' returns. It does not isolate a per-object or Take-only effect.

Both edited pairs began with 51 prerequisite candidates and returned zero new objects under the production copy-if-absent policy. The offsets edit hit the pinned Take source and ran only Offsets. The common edit ran both probes. Edited runs spent 0.427 s and 0.529 s respectively in normalization, with little downstream timing difference from suppressing returns. This identifies generation work to target on warm edits. It does not measure a replacement generator or an optimization that removes the probe checks. The paired table source trees were byte-identical in all three events.
