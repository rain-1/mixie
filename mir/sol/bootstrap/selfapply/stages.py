"""Bootstrap the complete ordinary Rattle optimizer from its own graph."""
import subprocess

from compile import OUT
from graph import Graph, image, pack, unpack


def native(packet, policy=1):
    raw = pack([policy, *packet])
    if len(raw) > 131072:
        raise ValueError("driver limit")
    proc = subprocess.run([OUT / "driver"], input=raw, stdout=subprocess.PIPE,
                          check=True, timeout=30)
    status, count, *words = map(int, proc.stdout.split())
    if count != len(words) or status and count:
        raise ValueError("invalid native cursor")
    return status, words


def request(words, fixed=1, fuel=100000):
    Graph(words)
    return [3, fixed, fuel, *words]


def install(name, source, fixed, result):
    status, words = result
    if (status or len(words) != len(source) or words[2:4] != [1, fixed]
            or words[:2] != source[:2] or words[4:6] != source[4:6]
            or words[6+4*source[1]:] != source[6+4*source[1]:]):
        raise ValueError("rejected stage or substituted payload")
    Graph(words)
    path = OUT / name
    path.write_bytes(pack(words))
    return Graph(unpack(path.read_bytes()))


def bootstrap():
    source = image([OUT / (crate + ".mir") for crate in ("core", "analysis", "emitter", "optimizer")],
                   "optimizer::specialize")
    (OUT / "s0.bin").write_bytes(pack(source))
    print("S0", len(source), "words", flush=True)
    packet = request(source)
    first = install("s1.bin", source, 1, native(packet))
    print("S1 folds", first.folds, "pruned", first.pruned, flush=True)
    if not first.folds or not first.pruned:
        raise ValueError("no self-specialization")
    second = install("s2.bin", source, 1, first.invoke(packet))
    print("S2 byte stability", second.words == first.words, flush=True)
    return source, first, second


if __name__ == "__main__":
    bootstrap()
