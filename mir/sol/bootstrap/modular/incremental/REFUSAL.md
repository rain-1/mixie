# Joint audit refusal

Run from the bootstrap directory with the pinned AnTT toolchain on PATH.
Supply a fully warm live store for the stock source tree. The test copies
its contents into a temporary directory before each case.

```sh
PYTHONPATH="$PWD/modular/incremental:$PWD" \
OANTT_REFUSAL_STORE=/path/to/warm/state \
python3 -m unittest -v modular/incremental/test_refusal.py
```

The live verifier restores the real pinned objects and runs the normal
guards. The tests inject a checker error, an incomplete dual-kernel
report, and an object change during the audit. Each case must raise at
the relevant boundary, skip any elaboration or publication, and preserve
the persistent file digests. The changed-object case also checks that
reporting is never reached.
