"""Validate the complete offline archive for the precommitted scale schedule."""

import workload


CPUS = (0, 1, 2, 4)
TIMINGS = ("cpu_ns", "audit_ns", "wall_ns", "rss_kib")


def validate(rows, pins):
    """Raise ValueError for archive drift. This does not run either kernel."""
    if pins.get("protocol") != workload.digest(workload.HERE / "PROTOCOL.md"):
        raise ValueError("protocol pin mismatch")
    graphs = pins["graphs"]
    schedule = [
        (round_id, mode, event, CPUS[(round_id + mode_index) % len(CPUS)])
        for round_id in range(4)
        for mode_index, mode in enumerate(workload.MODES)
        for event in (("cold",) if mode == "separate" else workload.EVENTS)
    ]
    if type(rows) is not list or len(rows) != len(schedule):
        raise ValueError(f"expected exactly {len(schedule)} ordered rows")

    for index, (row, (round_id, mode, event, cpu)) in enumerate(zip(rows, schedule)):
        here = f"row {index} (round {round_id}, {mode}/{event})"
        graph = workload.label(mode, event)
        if graph not in graphs:
            raise ValueError(f"{here}: missing pin {graph}")
        expected = workload.fields(graphs[graph])
        expected.update(round=round_id, mode=mode, event=event, cpu=cpu,
                        hits=workload.HITS[event] if mode == "staged" else [],
                        kernels=["new", "proved"])
        if type(row) is not dict or row.keys() != expected.keys() | set(TIMINGS):
            raise ValueError(f"{here}: unexpected row fields")
        for field, value in expected.items():
            if type(row[field]) is not type(value) or row[field] != value:
                raise ValueError(f"{here}: incorrect {field}")
        for field in TIMINGS:
            if type(row[field]) is not int or row[field] <= 0:
                raise ValueError(f"{here}: {field} must be a positive integer")
        if row["audit_ns"] > row["cpu_ns"]:
            raise ValueError(f"{here}: audit exceeds total CPU")
