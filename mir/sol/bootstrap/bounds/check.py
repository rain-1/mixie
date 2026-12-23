"""Check graph-pass capacities and fuel at the production entry points."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "selfapply"))
from graph import Graph, pack, slice_arg, successors, unpack
from stages import request

SENTINEL = 97


def require(condition, label):
    if not condition:
        raise ValueError(label)


def reachable(words, fixed):
    """Calculate the post-rewrite edges independently from the optimizer."""
    count = words[1]
    records = [words[6 + 4*i:10 + 4*i] for i in range(count)]
    incoming = {target for i, record in enumerate(records)
                if record[0] in (3, 4) for target in successors(i, record)}
    edges = [successors(i, record) for i, record in enumerate(records)]
    for i, (op, dst, arg, value) in enumerate(records[:-1]):
        follow = records[i + 1]
        if (op in (1, 2) and arg == 0 and i + 1 not in incoming
                and follow[:2] == [3, dst]):
            chosen = 2 if (op == 1) == (fixed == value) else 3
            edges[i + 1] = (follow[chosen],)
    require(all(0 <= target < count for row in edges for target in row),
            "graph successor outside the entry")
    seen = {0}
    pending = [0]
    while pending:
        for target in edges[pending.pop()]:
            if target not in seen:
                seen.add(target)
                pending.append(target)
    return len(seen)


def native(driver, packet):
    proc = subprocess.run([driver], input=pack([1, *packet]), stdout=subprocess.PIPE,
                          check=True, timeout=30)
    status, count, *words = map(int, proc.stdout.split())
    require(count == len(words), "invalid native cursor")
    return status, words


def raw(stage, packet, output_size, staged_size, scratch_size):
    # Call the same imported entry with independent capacities to expose the
    # individual guards. Capture the entire output, including any unused tail.
    output = slice_arg([SENTINEL] * output_size, False)
    work = [slice_arg([0] * n, False) for n in (staged_size, 0, 0, 0, scratch_size)]
    status, count = stage.run(slice_arg(packet), output, *work).fields
    data = output.fields[0].get()
    require(count <= output_size and (not status or count == 0)
            and all(value == SENTINEL for value in data[count:]),
            "invalid imported cursor or output mutation")
    return status, list(data[:count])


def check(directory):
    source, stage = [Graph(unpack((directory / f"s{i}.bin").read_bytes()))
                     for i in range(2)]
    require(stage.fixed == 1, "expected imported policy-1 S1")
    driver = directory / "driver"
    n, size = source.words[1], len(source.words)
    reached = reachable(source.words, stage.fixed)
    fuel = 2 * size + reached
    require(1 <= reached <= n and stage.pruned == n - reached, "reachability mismatch")
    packet = request(source.words, stage.fixed, fuel)
    success = (0, stage.words)
    require(native(driver, packet) == stage.invoke(packet) == success, "exact fuel")
    require(raw(stage, packet, size + 1, size, 2*n) == success, "exact work buffers")
    failures = [
        ("initial copy fuel", request(source.words, stage.fixed, size - 1), size, size, 2*n, 6),
        ("reachability fuel", request(source.words, stage.fixed, size + reached - 1),
         size, size, 2*n, 6),
        ("publication fuel", request(source.words, stage.fixed, fuel - 1), size, size, 2*n, 6),
        ("short output", packet, size - 1, size, 2*n, 3),
        ("short staging", packet, size, size - 1, 2*n, 3),
        ("short scratch", packet, size, size, 2*n - 1, 6),
        ("short header", packet[:9], size, size, 2*n, 1),
        ("short records", packet[:3 + 6 + 4*n - 1], size, size, 2*n, 1),
    ]
    for label, candidate, out, staged, scratch, status in failures:
        expected = (status, [])
        require(raw(stage, candidate, out, staged, scratch) == expected, label)
        if label.endswith("fuel") or label.startswith(("short header", "short records")):
            require(native(driver, candidate) == expected, f"native {label}")
    try:
        stage.invoke(packet[:-1])
    except ValueError:
        pass
    else:
        raise ValueError("checked request admitted an incomplete payload")
    print(json.dumps(dict(records=n, reachable=reached, image_words=size, fuel=fuel,
                          worst_case_fuel=2*size+n, scratch_words=2*n,
                          failures=[case[0] for case in failures],
                          rejected_incomplete_payload=True)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory with driver, s0.bin and s1.bin")
    check(parser.parse_args().directory.resolve())
