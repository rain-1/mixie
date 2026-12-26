"""Build isolated AnTT modules and audit their laws before use by another client."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import time
import tempfile
import resource

import lanes

import block
import definitions
from definitions import HERE, TABLE, LIB, command, project, require

CLAIMS = {"Offsets": ["walk-law", "full-blocks-law"],
          "Take": ["batch-law", "region-law"], "Join": ["join-law"],
          "Size": ["countFast-law"], "Front": ["prefix-law", "skip-law"],
          "One": ["readOne-law"], "Four": ["readFour-law", "putFour-law", "pushFour-law"],
          "Eight": ["readEight-law", "putEight-law", "pushEight-law"]}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def key(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def fingerprint():
    return dict(tools={t: digest(Path(shutil.which(t))) for t in ("antt", "antt-core")},
                generator={f: digest(HERE/f) for f in ("definitions.py", "block.py",
                                                        "Take.antt.in", "store.py", "lanes.py")},
                library=key({str(p.relative_to(LIB)): digest(p) for p in LIB.rglob("*")
                             if p.name == "antt-project.json" or p.suffix == ".antt"}),
                native=["nat"])


def identity(kind, width, env, table=TABLE):
    deps = ["Bytes"] + (["Checksum"] if kind in ("Front", "Offsets") else [])
    return dict(kind=kind, width=width, env=env,
                parents={name: digest(table / f"src/{name}.antt") for name in deps})


def audit(cache, names, log):
    flags = [v for name in names for v in ("--show", name)]
    r = command("antt-core", "--kernel", "both", "--allow-native-ext", "nat",
                "-j", "1", *flags, cache)
    log.write_text(r.stdout)
    rows = [s for s in r.stdout.splitlines() if s.startswith("-- it rests on ")]
    require(len(rows) == len(names) and all(s.endswith("; axioms: none") for s in rows)
            and r.stdout.rstrip().endswith("passed"), f"incomplete stock audit: {log}")


def verify(entry, identity):
    data = json.loads((entry / "receipt.json").read_text())
    require(entry.name == key(identity) and data["identity"] == identity, "stale specialization")
    stem = "Fast" + identity["kind"]
    require(data["source"] == digest(entry/f"src/{stem}.antt"), "source mismatch")
    require(data["object"] == digest(entry/f"cache/InstrTable.{stem}.oantt"), "object mismatch")
    return data


def prepare(store, kind, width, env):
    spec = identity(kind, width, env)
    entry = store / key(spec)
    if entry.exists():
        return entry, verify(entry, spec)
    store.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        work = Path(tmp)/"module"
        data = compile_module(work, spec)
        try:
            work.rename(entry)
        except OSError:
            if not entry.is_dir():
                raise
            winner = verify(entry, spec)
            require(data["object"] == winner["object"], "competing builds disagree")
    return entry, verify(entry, spec)


def cpu_ns():
    def total(who):
        usage = resource.getrusage(who)
        return usage.ru_utime + usage.ru_stime
    return round((total(resource.RUSAGE_CHILDREN) + total(resource.RUSAGE_SELF))*1e9)


def compile_module(work, spec):
    kind, width = spec["kind"], spec["width"]
    start, cpu = time.monotonic_ns(), cpu_ns()
    project(work, "InstrTable")
    imports = list(spec["parents"])
    for dep in imports:
        shutil.copyfile(TABLE/f"src/{dep}.antt", work/f"src/{dep}.antt")
    if kind in definitions.NAMES.values():
        require(definitions.NAMES.get(width) == kind, "unsupported fixed width")
        body, laws = definitions.generate(work/"probe", width)
        text = "from std.Path use refl, ◌≡◌\n" + body + laws
    elif kind == "Offsets":
        require(width == 32, "wire block size")
        text = lanes.generate(work/"probe")
    else:
        text = block.generate(kind, width, work/"probe")
    stem = "Fast" + kind
    module = work/f"src/{stem}.antt"
    module.write_text(text)
    (work/"src/Lib.antt").write_text("".join(f"pub mod {n}\n" for n in [*imports, stem]))
    command("antt", "check", "-j", "1", work/"src", cache=work/"cache")
    claims = [f"InstrTable.{stem}.{law}" for law in CLAIMS[kind]]
    audit(work/"cache", claims, work/"laws.log")
    data = dict(identity=spec, source=digest(module), claims=claims,
                object=digest(work/f"cache/InstrTable.{stem}.oantt"),
                build_ns=time.monotonic_ns()-start, cpu_ns=cpu_ns()-cpu)
    (work/"receipt.json").write_text(json.dumps(data, indent=2)+"\n")
    return data


def export(entries, folder, env):
    folder.mkdir()
    for entry, spec in entries:
        kind = spec["kind"]
        verify(entry, identity(kind, spec["width"], env))
        shutil.copyfile(entry/f"src/Fast{kind}.antt", folder/f"Fast{kind}.antt")


def install(entries, root, env):
    cache = root/"cache"
    cache.mkdir()
    for entry, spec in entries:
        kind = spec["kind"]
        verified = verify(entry, identity(kind, spec["width"], env))
        name = f"InstrTable.Fast{kind}.oantt"
        shutil.copyfile(entry/"cache"/name, cache/name)
        require(digest(cache/name) == verified["object"], "failed to install checked module")
