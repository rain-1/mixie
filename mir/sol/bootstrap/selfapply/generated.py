"""Adapter for running B1 requests through the returned S1 graph."""
from hashlib import sha256
import json

from compile import OUT
from graph import Graph, unpack

blob = (OUT / "s1.bin").read_bytes()
manifest = json.loads((OUT / "stage-manifest.json").read_text())
if manifest["artifacts"]["s1.bin"] != {"size_bytes": len(blob), "sha256": sha256(blob).hexdigest()}:
    raise ValueError("S1 differs from the checked run")
stage = Graph(unpack(blob))
if stage.fixed != 1 or not stage.folds:
    raise ValueError("expected policy-specialized graph")
emit = stage.emit
