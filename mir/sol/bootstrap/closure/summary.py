"""Validate the complete eight-run replay matrix and emit a small review record."""
import json
import sys
from pathlib import Path

from check import TARGETS, validate_replay


def summarize(data):
    if data["targets"] != list(TARGETS) or set(data["target_hashes"]) != set(TARGETS):
        raise ValueError("unexpected optimizer targets")
    result = {k: data[k] for k in ("baseline", "reduced", "target_hashes", "omitted")}
    result["directory_items"] = len(data["target_directory_closure"])
    result["replays"] = {}
    for kernel in ("proved", "new"):
        for variant in ("baseline", "reduced"):
            for mode in ("cold", "warm"):
                key = f"{kernel}-{variant}-{mode}"
                run = data["replays"][key]
                validate_replay(result, kernel, run, data[variant]["items"])
                result["replays"][key] = {k: run[k] for k in ("items", "seconds")}
    return result


if __name__ == "__main__":
    print(json.dumps(summarize(json.loads(Path(sys.argv[1]).read_text())), indent=2))
