# Scale generated-source cache

Run from the probe checkout's `mir/sol/bootstrap` directory after sourcing the
remote scale environment.

```sh
PYTHONPATH="$ROOT/mixie/mir/sol/bootstrap/modular/scale" \
  taskset -c 5 python3 -m unittest discover -s modular/probes -p test_source.py -v
```

The tests call the integrated scale stage and exercise real table edits,
dependency identities, source-cache reads and writes, and digest validation.
The two generators return the reviewed source fixtures on a miss, so this
suite requires neither live reduction nor kernel checks.
