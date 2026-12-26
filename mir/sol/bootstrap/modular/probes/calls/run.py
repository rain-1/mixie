"""Audit Python-launched subprocesses and checked graph membership."""
import argparse
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bootstrap", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("mode", choices=("direct", "fast"))
    args = parser.parse_args()
    sys.path.insert(0, str(args.bootstrap.resolve() / "modular/incremental"))
    import verify

    calls = []

    def record(event, details):
        if event == "subprocess.Popen":
            calls.append(tuple(map(str, details[1])))

    sys.addaudithook(record)
    scratch = args.scratch.resolve()
    scratch.mkdir()
    events = ("cold", "restart") if args.mode == "direct" else ("cold",)
    for event in events:
        calls.clear()
        work = scratch / event
        result = verify.execute(work, scratch / "state", args.mode, event)
        graph = sorted(str(path.relative_to(work / "cache"))
                       for path in (work / "cache").rglob("*.oantt"))
        probe_modules = [name for name in graph if "probe" in name.lower()]
        kernels = [line.removeprefix("kernel: ") for line in
                   (work / "joint-audit.log").read_text().splitlines()
                   if line.startswith("kernel: ")]
        elaborations = [argv for argv in calls if argv[:2] == ("antt", "check")
                        and Path(argv[-1]).is_relative_to(work)
                        and not any(part.startswith("probe-") for part in
                                    Path(argv[-1]).relative_to(work).parts)]
        joint = [argv for argv in calls if argv[:3] == ("antt-core", "--kernel", "both")
                 and Path(argv[-1]) == work / "cache"]
        auxiliary = [argv for argv in calls if argv not in elaborations and argv not in joint]
        verify.require(len(joint) == 1 and kernels == ["new", "proved"], "missing joint replay")
        verify.require(len(elaborations) == len(result["roots"]), "root invocation mismatch")
        verify.require(not probe_modules and sum("/" not in name for name in graph) == result["modules"], "unexpected graph")
        if args.mode == "direct":
            verify.require(not auxiliary, f"unexpected auxiliary invocations: {auxiliary!r}")
            expected = [] if event == "cold" else ["Offsets", "Take"]
            verify.require(result["hits"] == expected, "source-cache state mismatch")
        print(json.dumps(dict(mode=args.mode, event=event, calls=len(calls),
                              root_checks=len(elaborations), joint_replays=len(joint),
                              auxiliary=[list(argv[:2]) for argv in auxiliary],
                              kernels=kernels, modules=result["modules"], probe_modules=probe_modules,
                              hits=result["hits"], restored=result["restored"],
                              objects=result["objects"])), flush=True)


if __name__ == "__main__":
    main()
